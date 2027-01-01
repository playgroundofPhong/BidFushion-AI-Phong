"""
Cascade re-evaluation: khi HSNL thay đổi → re-evaluate các tiêu chí
FAILED/INSUFFICIENT ở tất cả gói thầu đang mở của company.

Chạy trong background thread (sync SQLAlchemy).
"""
import json
import logging
import time
from datetime import date, datetime, timezone

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import settings
from app.agents.shared.canonical_taxonomy import (
    classify_requirement,
    compute_final_score,
    compute_keyword_score,
)
from app.agents.shared.capability_indexer import retrieve_evidence
from app.agents.shared.llm_client import call_llm_json
from app.core.normalize import conclusion_is_pass, conclusion_is_fail

logger = logging.getLogger(__name__)


def _sync_engine():
    url = settings.DATABASE_URL_SYNC
    if "psycopg2" not in url and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+psycopg2://")
    return create_engine(url, echo=False)


def _reindex_company_from_db(engine, company_id: str) -> None:
    """Re-embed current Postgres HSNL rows into Qdrant before re-evaluating."""
    try:
        from app.agents.pipeline.graph import _load_capabilities
        from app.agents.shared.capability_indexer import index_capabilities
        with Session(engine) as session:
            capabilities = _load_capabilities(session, company_id)
        col = index_capabilities(company_id, capabilities)
        logger.info(f"[reevaluate] Re-indexed Qdrant collection {col} for company={company_id[:8]}")
    except Exception as e:
        logger.warning(f"[reevaluate] Qdrant re-index skipped ({e})")


def reevaluate_current_tender(
    tender_id: str,
    company_id: str,
    requirement_id: str | None,
    include_passed: bool = False,
    reindex: bool = True,
) -> dict:
    """
    Re-evaluate the current tender after activity completion or HSNL update.
    If requirement_id is provided, only re-evaluate that specific requirement.
    If include_passed=True, re-evaluate ALL requirements (catches expired/deleted certs).
    Otherwise, re-evaluate FAILED/INSUFFICIENT requirements.
    Then recalculate win probability.
    """
    logger.info(
        f"[reevaluate_current] tender={tender_id[:8]} req={requirement_id} include_passed={include_passed}"
    )
    engine = _sync_engine()
    try:
        if reindex:
            _reindex_company_from_db(engine, company_id)
        with Session(engine) as session:
            row = session.execute(text(
                "SELECT title, ai_analysis_result FROM tenders WHERE id = :id"
            ), {"id": tender_id}).fetchone()
            if not row:
                return {"error": "Tender not found"}
            title, analysis_json = row

        result = _reevaluate_tender(
            engine, tender_id, title, company_id, analysis_json,
            target_requirement_id=requirement_id,
            include_passed=include_passed,
        )
        logger.info(
            f"[reevaluate_current] tender={tender_id[:8]}: "
            f"{result['reevaluated']} re-evaluated, {result['upgraded']} upgraded"
        )
        return result
    except Exception as e:
        logger.error(f"[reevaluate_current] FAILED: {e}", exc_info=True)
        return {"error": str(e)}
    finally:
        engine.dispose()


def run_cascade_reevaluation(
    company_id: str,
    event_id: str,
    source_tender_id: str | None = None,
    include_passed: bool = False,
    reindex: bool = True,
) -> dict:
    """
    Re-evaluate requirements across all ANALYZED tenders for the given company.
    Re-indexes Qdrant first so manual HSNL edits are immediately visible.
    """
    logger.info(f"[reevaluate] START company={company_id[:8]} event={event_id[:8]} include_passed={include_passed}")
    t0 = time.time()
    engine = _sync_engine()
    summary = {"tenders_checked": 0, "requirements_reevaluated": 0, "upgraded": 0, "downgraded": 0, "details": []}

    try:
        if reindex:
            _reindex_company_from_db(engine, company_id)
        with Session(engine) as session:
            # Find all ANALYZED tenders for this company
            rows = session.execute(text(
                "SELECT id, title, ai_analysis_result FROM tenders "
                "WHERE company_id = :cid AND UPPER(status) = 'ANALYZED' "
                "AND ai_analysis_result IS NOT NULL"
            ), {"cid": company_id}).fetchall()

            # Exclude the source tender — it's already re-evaluated by reevaluate_current_tender
            if source_tender_id:
                rows = [r for r in rows if str(r[0]) != source_tender_id]

            if not rows:
                logger.info("[reevaluate] No other ANALYZED tenders to cascade")
                return summary

            summary["tenders_checked"] = len(rows)

        # Process each tender (OTHER tenders only)
        for tender_id, tender_title, analysis_json in rows:
            tender_detail = _reevaluate_tender(
                engine, str(tender_id), tender_title, company_id, analysis_json,
                include_passed=include_passed,
            )
            if tender_detail["upgraded"] > 0 or tender_detail.get("downgraded", 0) > 0:
                summary["details"].append(tender_detail)
                summary["requirements_reevaluated"] += tender_detail["reevaluated"]
                summary["upgraded"] += tender_detail["upgraded"]
                summary["downgraded"] += tender_detail.get("downgraded", 0)

        # Update the event record with reevaluation results
        with Session(engine) as session:
            session.execute(text(
                "UPDATE capability_events SET reevaluation_result = :r WHERE id = :eid"
            ), {"r": json.dumps(summary, ensure_ascii=False), "eid": event_id})
            session.commit()

        elapsed = round(time.time() - t0, 1)
        logger.info(
            f"[reevaluate] DONE in {elapsed}s: "
            f"{summary['tenders_checked']} tenders, "
            f"{summary['requirements_reevaluated']} re-evaluated, "
            f"{summary['upgraded']} upgraded"
        )
        return summary

    except Exception as e:
        logger.error(f"[reevaluate] FAILED: {e}", exc_info=True)
        return summary
    finally:
        engine.dispose()


def _reevaluate_tender(
    engine, tender_id: str, tender_title: str, company_id: str, analysis_json,
    target_requirement_id: str | None = None,
    include_passed: bool = False,
) -> dict:
    """Re-evaluate requirements for one tender.

    If target_requirement_id is given, re-evaluate only that requirement (regardless of status).
    If include_passed=True, re-evaluate ALL requirements (catches expired/deleted certs).
    Otherwise, re-evaluate all FAILED/INSUFFICIENT requirements.
    """
    detail = {"tender_id": tender_id, "title": tender_title, "reevaluated": 0, "upgraded": 0, "downgraded": 0, "changes": []}

    try:
        analysis = json.loads(analysis_json) if isinstance(analysis_json, str) else analysis_json
    except (json.JSONDecodeError, TypeError):
        return detail

    matching = analysis.get("matching", {})
    matching_results = matching.get("matching_results", [])
    if not matching_results:
        return detail

    # Filter requirements to re-evaluate
    to_reevaluate = []
    for i, m in enumerate(matching_results):
        if target_requirement_id:
            # Targeted: re-evaluate this specific requirement (any status)
            if m.get("requirement_id") == target_requirement_id:
                to_reevaluate.append((i, m))
        elif include_passed:
            to_reevaluate.append((i, m))
        else:
            # Cascade: only re-evaluate FAILED or INSUFFICIENT
            conclusion = m.get("conclusion", "")
            if conclusion_is_fail(conclusion) or (
                not conclusion_is_pass(conclusion) and not conclusion_is_fail(conclusion)
            ):
                to_reevaluate.append((i, m))

    if not to_reevaluate:
        return detail

    logger.info(f"[reevaluate] Tender {tender_id[:8]}: {len(to_reevaluate)} requirements to re-evaluate")
    changed = False

    from app.agents.shared.deterministic_checks import (
        compute_win_probability,
        detect_external_attachment,
        evaluate_financial_requirement,
    )

    with Session(engine) as session:
        fin_rows = session.execute(text(
            "SELECT year, revenue, equity, total_assets, credit_line, audited "
            "FROM financials WHERE company_id = :cid"
        ), {"cid": company_id}).fetchall()
        financials = [dict(r._mapping) for r in fin_rows]

    for idx, req in to_reevaluate:
        req_text = req.get("raw_text", "")
        if not req_text:
            continue

        detail["reevaluated"] += 1
        old_conclusion = req.get("conclusion", "")

        cls = classify_requirement(req_text, req.get("category") or req.get("group"))
        canonical_key = cls["canonical_key"]
        if cls.get("declaration_only") or cls.get("evaluation_only"):
            continue
        att_hint = detect_external_attachment(req_text) or {}

        wide_k = canonical_key in ("NHAN_SU_CHU_CHOT", "HD_TUONG_TU", "THIET_BI")
        raw_evidence = retrieve_evidence(
            company_id,
            req_text,
            top_k=10 if wide_k else 6,
            evidence_type_filter=cls["allowed_types"] or None,
            score_threshold=0.45,
        )
        ranked = []
        for ev in raw_evidence:
            sem = float(ev.get("score", 0.0) or 0.0)
            kw = compute_keyword_score(req_text, f"{ev.get('source_name','')} {ev.get('text','')}", cls["keywords"])
            fin = compute_final_score(sem, kw)
            if fin >= 0.40:
                ranked.append({**ev, "semantic_score": sem, "keyword_score": kw, "final_score": fin})
        ranked.sort(key=lambda x: x["final_score"], reverse=True)
        top_evidence = ranked[:8] if wide_k else ranked[:4]

        fin_det = evaluate_financial_requirement(canonical_key, req_text, financials)
        if fin_det is not None:
            result = fin_det
        else:
            evidence_text = "\n".join([
                f"- [{e['evidence_type']}] {e['source_name']} (sim={e['semantic_score']:.2f}, kw={e['keyword_score']:.2f}): {e['text']}"
                for e in top_evidence
            ])

            today_iso = date.today().isoformat()
            prompt = (
                f'HÔM NAY LÀ: {today_iso}. Dùng ngày này để kiểm tra hạn chứng chỉ (hạn < {today_iso} là ĐÃ HẾT HẠN) và năm tài chính gần nhất. '
                f'Đánh giá DN có đáp ứng tiêu chí HSMT không. Trả JSON thuần:\n'
                f'{{"requirement_id":"{req.get("requirement_id", "")}","conclusion":"Đạt|Không đạt|Chưa đủ căn cứ",'
                f'"evidence_used":["tên"],"reasoning":"giải thích","gap":null}}\n\n'
                f'TIÊU CHÍ ({canonical_key}): {req_text}\nLOẠI: {req.get("type", "bắt buộc")}\n\n'
                f'BẰNG CHỨNG (MỚI CẬP NHẬT):\n{evidence_text}'
            )

        try:
            if fin_det is None:
                result = call_llm_json(prompt=prompt, model="V Flash", temperature=0, max_tokens=500, step="reevaluate")
                if not isinstance(result, dict):
                    raise ValueError(f"Expected dict from LLM, got {type(result).__name__}")
            new_conclusion = result.get("conclusion", "")

            # Always update the matching result with fresh evaluation + canonical_key + matched_evidence
            matching_results[idx]["canonical_key"] = canonical_key
            if att_hint:
                matching_results[idx].update(att_hint)
            matching_results[idx]["matched_evidence"] = [
                {
                    "source_id": e.get("source_id", ""),
                    "evidence_type": e.get("evidence_type", ""),
                    "source_name": e.get("source_name", ""),
                    "semantic_score": e["semantic_score"],
                    "keyword_score": e["keyword_score"],
                    "final_score": e["final_score"],
                }
                for e in top_evidence
            ]
            matching_results[idx]["conclusion"] = new_conclusion
            matching_results[idx]["reasoning"] = result.get("reasoning", "")
            matching_results[idx]["evidence_used"] = result.get("evidence_used", [])
            matching_results[idx]["gap"] = result.get("gap") if not conclusion_is_pass(new_conclusion) else None
            matching_results[idx]["reevaluated_at"] = datetime.now(timezone.utc).isoformat()
            matching_results[idx]["previous_conclusion"] = old_conclusion
            changed = True

            # Track upgrades (non-PASS → PASS) and downgrades (PASS → non-PASS)
            if conclusion_is_pass(new_conclusion) and not conclusion_is_pass(old_conclusion):
                detail["upgraded"] += 1
                detail["changes"].append({
                    "requirement_id": req.get("requirement_id"),
                    "raw_text": req_text[:100],
                    "old_conclusion": old_conclusion,
                    "new_conclusion": new_conclusion,
                    "new_reasoning": result.get("reasoning", ""),
                })
            elif conclusion_is_pass(old_conclusion) and not conclusion_is_pass(new_conclusion):
                detail["downgraded"] += 1
                detail["changes"].append({
                    "requirement_id": req.get("requirement_id"),
                    "raw_text": req_text[:100],
                    "old_conclusion": old_conclusion,
                    "new_conclusion": new_conclusion,
                    "new_reasoning": result.get("reasoning", ""),
                })

        except Exception as e:
            logger.warning(f"[reevaluate] LLM error for req {req.get('requirement_id')}: {e}")

    # If anything changed, update the tender's analysis and win_probability
    if changed:
        # Recount
        passed = sum(1 for m in matching_results if conclusion_is_pass(m.get("conclusion")))
        failed = sum(1 for m in matching_results if conclusion_is_fail(m.get("conclusion")))
        total = len(matching_results)
        gaps = sum(1 for m in matching_results if m.get("gap"))

        analysis["matching"]["matching_results"] = matching_results
        analysis["matching"]["summary"] = {
            "total": total, "passed": passed, "failed": failed,
            "insufficient": total - passed - failed, "gaps": gaps,
        }
        analysis["matching"]["last_reevaluated_at"] = datetime.now(timezone.utc).isoformat()

        # Recalculate win probability deterministically
        win_result = compute_win_probability(matching_results, tender_title)
        analysis["win_probability"] = win_result

        # Save updated analysis to DB + sync normalized tables (extracted_requirements, evidence_matches)
        with Session(engine) as session:
            session.execute(text(
                "UPDATE tenders SET ai_analysis_result = :a, "
                "win_probability = :wp, updated_at = now() "
                "WHERE id = :tid"
            ), {
                "a": json.dumps(analysis, ensure_ascii=False),
                "wp": win_result.get("win_probability") if isinstance(win_result, dict) else None,
                "tid": tender_id,
            })
            try:
                from app.agents.shared.persistence import persist_analysis_tables
                persist_analysis_tables(
                    session=session,
                    tender_id=tender_id,
                    requirements=analysis.get("requirements", []),
                    matching_results=matching_results,
                )
            except Exception as pe:
                logger.warning(f"[reevaluate] persist_analysis_tables failed: {pe}")
            session.commit()

        logger.info(f"[reevaluate] Updated tender {tender_id[:8]}: {detail['upgraded']} requirements upgraded")

    return detail
