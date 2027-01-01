"""
API: Trigger + poll AI analysis pipeline.
POST /tenders/{id}/analyze — trigger background pipeline
POST /tenders/{id}/reevaluate — re-evaluate matching with current evidence
GET  /tenders/{id}/analysis — get results + cost
"""
import json
import logging
import tempfile
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, Query
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import NotFoundException
from app.core.storage import minio_client
from app.dal.tender_dal import TenderDAL
from app.dependencies import CurrentUser, DBSession

router = APIRouter()
logger = logging.getLogger(__name__)


def _get_sync_engine():
    sync_url = settings.DATABASE_URL_SYNC
    # Force psycopg2 driver (installed as psycopg2-binary)
    if "psycopg2" not in sync_url and "+asyncpg" not in sync_url:
        sync_url = sync_url.replace("postgresql://", "postgresql+psycopg2://")
    return create_engine(sync_url, echo=False)


def _run_pipeline(tender_id: str):
    """Full AI pipeline — runs in background thread (fully sync)."""
    import sys
    # Ensure logging works in thread
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s', stream=sys.stderr, force=True)

    from app.agents.shared.cost_tracker import reset_tracker
    from app.agents.shared.pdf_pipeline import process_pdf
    from app.agents.shared.toc_extractor import extract_toc
    from app.agents.shared.requirement_extractor import extract_requirements
    from app.agents.shared.capability_indexer import index_capabilities, retrieve_evidence
    from app.agents.shared.llm_client import call_llm_json

    logger.info(f"Pipeline STARTED for tender {tender_id}")
    tracker = reset_tracker()
    engine = _get_sync_engine()

    try:
        with Session(engine) as session:
            # Load tender
            row = session.execute(text(
                "SELECT title, tender_code, estimated_value, procuring_entity, company_id "
                "FROM tenders WHERE id = :id"
            ), {"id": tender_id}).fetchone()
            if not row:
                logger.error(f"Tender {tender_id} not found")
                return

            title, tender_code, estimated_value, procuring_entity, company_id = row

            # Get PDF
            doc_row = session.execute(text(
                "SELECT file_name, file_path FROM tender_documents "
                "WHERE tender_id = :id AND content_type = 'application/pdf' LIMIT 1"
            ), {"id": tender_id}).fetchone()
            if not doc_row:
                raise RuntimeError("No PDF document found")

            file_name, file_path = doc_row
            company_id_str = str(company_id)

        # === Node 0: PDF → Markdown ===
        logger.info("=== Node 0: PDF → Markdown ===")
        pdf_data = minio_client.download_file(file_path)
        work_dir = Path(tempfile.mkdtemp(prefix=f"bf_{tender_id[:8]}_"))
        pdf_path = work_dir / file_name
        pdf_path.write_bytes(pdf_data)

        extraction = process_pdf(str(pdf_path), output_dir=str(work_dir))

        # === Node 1: TOC ===
        logger.info("=== Node 1: TOC Extraction ===")
        toc = extract_toc(extraction.markdown_path, output_dir=str(work_dir))

        # === Node 2: Requirement Extraction (full text, source tracing) ===
        logger.info("=== Node 2: Requirement Extraction ===")
        requirements = extract_requirements(extraction.markdown_path, toc, str(work_dir))

        # === Node 3: Index capabilities + Evidence matching ===
        logger.info("=== Node 3: Evidence Matching ===")
        # Load capabilities
        capabilities = _load_capabilities(engine, company_id_str)

        # Index capabilities → Qdrant (or reuse existing)
        index_capabilities(company_id_str, capabilities)

        # Match each requirement
        matching_results = []
        for req in requirements:
            req_text = req.get("raw_text", "")
            if not req_text:
                continue

            # Retrieve top-5 evidence from Qdrant
            evidence = retrieve_evidence(company_id_str, req_text, top_k=5)
            evidence_text = "\n".join([f"- [{e['evidence_type']}] {e['source_name']}: {e['text']}" for e in evidence[:3]])

            # LLM evaluate
            prompt = f"""Đánh giá doanh nghiệp có đáp ứng tiêu chí HSMT không. Trả JSON thuần:
{{"requirement_id":"{req['id']}","conclusion":"Đạt|Không đạt|Chưa đủ căn cứ","evidence_used":["tên"],"reasoning":"giải thích","gap":null}}

TIÊU CHÍ: {req_text}
LOẠI: {req.get('type','bắt buộc')}

BẰNG CHỨNG:
{evidence_text}"""

            try:
                result = call_llm_json(prompt=prompt, model="V Flash", temperature=0, max_tokens=500)
                result["source_page"] = req.get("source_page")
                result["source_bbox"] = req.get("source_bbox")
                result["category"] = req.get("group")
                result["type"] = req.get("type")
                result["raw_text"] = req_text
                matching_results.append(result)
            except Exception as e:
                matching_results.append({
                    "requirement_id": req["id"], "conclusion": "Chưa đủ căn cứ",
                    "reasoning": f"Lỗi: {str(e)[:100]}", "evidence_used": [],
                    "source_page": req.get("source_page"), "raw_text": req_text,
                    "category": req.get("group"), "type": req.get("type"),
                })

        # === Node 4: Win probability ===
        logger.info("=== Node 4: Win Probability ===")
        from app.core.normalize import conclusion_is_pass, conclusion_is_fail
        passed = sum(1 for m in matching_results if conclusion_is_pass(m.get("conclusion")))
        failed = sum(1 for m in matching_results if conclusion_is_fail(m.get("conclusion")))
        gaps = [m for m in matching_results if m.get("gap")]

        summary_text = f"Đạt: {passed}/{len(matching_results)}, Không đạt: {failed}, Gaps: {len(gaps)}"
        try:
            win_result = call_llm_json(
                prompt=f"""Đánh giá khả năng trúng thầu. Trả JSON thuần:
{{"win_probability":0.0-1.0,"confidence_level":"high|medium|low","strengths":["..."],"weaknesses":["..."],"reasoning":"..."}}

GÓI THẦU: {title} — {estimated_value or 0:,} VND — {procuring_entity}
KẾT QUẢ ĐỐI CHIẾU: {summary_text}
GAPS: {json.dumps([g.get('gap','') for g in gaps], ensure_ascii=False)}""",
                model="V Flash", temperature=0, max_tokens=1000,
            )
        except Exception as e:
            win_result = {"win_probability": None, "reasoning": str(e)}

        # Compile result
        cost_summary = tracker.summary()
        analysis_result = {
            "status": "completed",
            "toc": toc,
            "requirements": requirements,
            "matching": {
                "matching_results": matching_results,
                "summary": {"total": len(matching_results), "passed": passed, "failed": failed, "gaps": len(gaps)},
            },
            "win_probability": win_result,
            "cost": cost_summary,
        }

        # Save to DB
        with Session(engine) as session:
            session.execute(text(
                "UPDATE tenders SET status = :s, ai_analysis_result = :a, "
                "win_probability = :wp, win_probability_basis = :wpb, updated_at = now() "
                "WHERE id = :id"
            ), {
                "s": "ANALYZED", "a": json.dumps(analysis_result, ensure_ascii=False),
                "wp": win_result.get("win_probability"),
                "wpb": win_result.get("confidence_level", "scoring_model"),
                "id": tender_id,
            })
            session.commit()

        logger.info(f"Pipeline COMPLETE: {tender_id} — {len(requirements)} requirements, {passed}/{len(matching_results)} passed, win={win_result.get('win_probability')}")
        logger.info(f"Cost: {cost_summary['total_calls']} calls, {cost_summary['total_tokens']:,} tokens, ${cost_summary['total_cost_usd']:.4f}")

    except Exception as e:
        logger.error(f"Pipeline FAILED: {tender_id} — {e}", exc_info=True)
        try:
            with Session(engine) as session:
                session.execute(text(
                    "UPDATE tenders SET status = 'OPEN', ai_analysis_result = :a, updated_at = now() WHERE id = :id"
                ), {"a": json.dumps({"status": "error", "error": str(e)}, ensure_ascii=False), "id": tender_id})
                session.commit()
        except Exception:
            pass
    finally:
        engine.dispose()


def _load_capabilities(engine, company_id: str) -> dict:
    with Session(engine) as session:
        def q(table):
            rows = session.execute(text(f"SELECT * FROM {table} WHERE company_id = :cid"), {"cid": company_id}).fetchall()
            result = []
            for row in rows:
                d = dict(row._mapping)
                for k, v in d.items():
                    if hasattr(v, 'isoformat'): d[k] = v.isoformat()
                    elif hasattr(v, 'hex'): d[k] = str(v)
                result.append(d)
            return result

        company_row = session.execute(text("SELECT * FROM companies WHERE id = :cid"), {"cid": company_id}).fetchone()
        company = {}
        if company_row:
            company = dict(company_row._mapping)
            for k, v in company.items():
                if hasattr(v, 'isoformat'): company[k] = v.isoformat()
                elif hasattr(v, 'hex'): company[k] = str(v)

        return {
            "company": company,
            "contracts": q("contracts"),
            "personnel": q("personnel"),
            "financials": q("financials"),
            "certifications": q("certifications"),
            "partners": q("partners"),
            "equipment": q("equipment"),
        }


@router.post("/{tender_id}/analyze")
async def analyze_tender(
    tender_id: uuid.UUID,
    session: DBSession,
    current_user: CurrentUser,
    force_refresh: bool = Query(False, description="True để bóc tách lại PDF từ đầu thay vì tái sử dụng cache Stage 1"),
) -> dict:
    from app.core.rate_limiter import check_analysis_rate
    from app.core.exceptions import BadRequestException

    # Rate limiting: max 5 analyses per hour per user
    allowed = await check_analysis_rate(str(current_user.id))
    if not allowed:
        raise BadRequestException("Quá nhiều yêu cầu phân tích. Vui lòng chờ và thử lại sau.")

    dal = TenderDAL(session)
    tender = await dal.get_with_documents(tender_id)
    if not tender:
        raise NotFoundException("Gói thầu không tồn tại")

    # Multi-tenant: user chỉ phân tích gói thầu của company mình
    if current_user.company_id and tender.company_id != current_user.company_id:
        raise BadRequestException("Bạn không có quyền phân tích gói thầu này")

    if not [d for d in tender.documents if d.content_type == "application/pdf"]:
        raise NotFoundException("Chưa có file PDF")

    # Check not already analyzing
    if tender.status and tender.status.lower() == "analyzing":
        return {"message": "Gói thầu đang được phân tích", "tender_id": str(tender_id), "status": "analyzing"}

    # Reset old AI-generated activities when re-analyzing
    from app.dal.activity_dal import ActivityDAL
    activity_dal = ActivityDAL(session)
    deleted_count = await activity_dal.delete_ai_generated(tender_id)
    if deleted_count:
        logger.info(f"Reset {deleted_count} AI-generated activities for tender {tender_id}")

    await dal.update(tender_id, status="ANALYZING")
    await session.commit()

    from app.agents.pipeline.graph import run_analysis
    thread = threading.Thread(target=run_analysis, args=(str(tender_id), force_refresh), daemon=True)
    thread.start()

    return {
        "message": "Đang bóc tách lại từ đầu" if force_refresh else "Đang phân tích gói thầu (tự tái sử dụng cache Stage 1 nếu có)",
        "tender_id": str(tender_id),
        "status": "analyzing",
        "force_refresh": force_refresh,
    }


@router.get("/{tender_id}/analysis")
async def get_analysis(
    tender_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> dict:
    dal = TenderDAL(session)
    tender = await dal.get_by_id(tender_id)
    if not tender:
        raise NotFoundException("Gói thầu không tồn tại")
    if current_user.company_id and tender.company_id != current_user.company_id:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("Bạn không có quyền xem phân tích gói thầu của công ty khác")

    return {
        "tender_id": str(tender_id),
        "status": tender.status,
        "win_probability": tender.win_probability,
        "win_probability_basis": tender.win_probability_basis,
        "analysis": tender.ai_analysis_result,
    }


@router.post("/{tender_id}/reevaluate")
async def reevaluate_tender(
    tender_id: uuid.UUID,
    session: DBSession,
    current_user: CurrentUser,
    include_passed: bool = Query(False, description="True để quét lại cả tiêu chí đã Đạt (phát hiện chứng chỉ hết hạn/bị xóa)"),
) -> dict:
    """Re-evaluate requirements with fresh Qdrant HSNL evidence (reusing Stage 1 extraction), then recalculate win probability."""
    from app.core.exceptions import BadRequestException

    dal = TenderDAL(session)
    tender = await dal.get_by_id(tender_id)
    if not tender:
        raise NotFoundException("Gói thầu không tồn tại")
    if current_user.company_id and tender.company_id != current_user.company_id:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("Bạn không có quyền xem phân tích gói thầu của công ty khác")

    if not tender.ai_analysis_result:
        raise BadRequestException("Gói thầu chưa được phân tích")

    if current_user.company_id and tender.company_id != current_user.company_id:
        raise BadRequestException("Bạn không có quyền đánh giá lại gói thầu này")

    company_id = str(tender.company_id) if tender.company_id else None
    if not company_id:
        raise BadRequestException("Gói thầu chưa gắn công ty")

    def _run():
        from app.agents.shared.reevaluate import reevaluate_current_tender
        reevaluate_current_tender(
            str(tender_id), company_id, requirement_id=None, include_passed=include_passed
        )

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return {
        "message": "Đang đánh giá lại gói thầu",
        "tender_id": str(tender_id),
        "status": "reevaluating",
        "include_passed": include_passed,
    }


@router.get("/cache/by-hash/{file_hash}")
async def lookup_cached_analysis_by_hash(
    file_hash: str, session: DBSession, current_user: CurrentUser,
) -> dict:
    """Kiểm tra file PDF (SHA-256) đã từng được quét chưa để tái sử dụng kết quả ngay."""
    company_clause = "AND t.company_id = CAST(:cid AS uuid)" if current_user.company_id else ""
    params: dict = {"fh": file_hash.strip().lower()}
    if current_user.company_id:
        params["cid"] = str(current_user.company_id)
    row = (
        await session.execute(
            text(
                "SELECT t.id, t.tender_code, t.title, t.status, t.win_probability, "
                "td.file_name, t.updated_at "
                "FROM tender_documents td "
                "JOIN tenders t ON t.id = td.tender_id "
                f"WHERE td.file_hash = :fh AND t.ai_analysis_result IS NOT NULL {company_clause} "
                "ORDER BY t.updated_at DESC LIMIT 1"
            ),
            params,
        )
    ).fetchone()
    if not row:
        return {"found": False, "file_hash": file_hash}
    return {
        "found": True,
        "file_hash": file_hash,
        "tender_id": str(row[0]),
        "tender_code": row[1],
        "title": row[2],
        "status": row[3],
        "win_probability": row[4],
        "file_name": row[5],
        "analyzed_at": row[6].isoformat() if row[6] else None,
    }


@router.get("/requirements/by-key/{canonical_key}")
async def list_requirements_by_canonical_key(
    canonical_key: str, session: DBSession, current_user: CurrentUser,
) -> dict:
    """Tra cứu tái sử dụng chéo giữa các gói thầu cùng canonical_key (VD: HD_TUONG_TU, BCTC_DTBQ, CHUNG_CHI_ISO)."""
    company_clause = "AND t.company_id = CAST(:cid AS uuid)" if current_user.company_id else ""
    params: dict = {"ck": canonical_key.strip().upper()}
    if current_user.company_id:
        params["cid"] = str(current_user.company_id)
    rows = (
        await session.execute(
            text(
                "SELECT r.id, r.tender_id, t.tender_code, t.title, r.req_code, r.section, "
                "r.content, r.requirement_type, r.source_page, "
                "COUNT(m.id) AS match_count, MAX(m.final_score) AS best_score "
                "FROM extracted_requirements r "
                "JOIN tenders t ON t.id = r.tender_id "
                "LEFT JOIN evidence_matches m ON m.requirement_id = r.id "
                f"WHERE r.canonical_key = :ck {company_clause} "
                "GROUP BY r.id, t.tender_code, t.title "
                "ORDER BY r.created_at DESC LIMIT 100"
            ),
            params,
        )
    ).fetchall()
    return {
        "canonical_key": canonical_key.strip().upper(),
        "count": len(rows),
        "items": [
            {
                "requirement_id": str(r[0]),
                "tender_id": str(r[1]),
                "tender_code": r[2],
                "tender_title": r[3],
                "req_code": r[4],
                "section": r[5],
                "content": r[6],
                "requirement_type": r[7],
                "source_page": r[8],
                "match_count": r[9],
                "best_score": round(float(r[10]), 4) if r[10] is not None else None,
            }
            for r in rows
        ],
    }


@router.get("/{tender_id}/requirements")
async def get_tender_requirements_table(
    tender_id: uuid.UUID, session: DBSession, current_user: CurrentUser,
) -> dict:
    """Đọc output HSMT đã chuẩn hóa từ bảng `extracted_requirements` + `evidence_matches`."""
    dal = TenderDAL(session)
    tender = await dal.get_by_id(tender_id)
    if not tender:
        raise NotFoundException("Gói thầu không tồn tại")
    if current_user.company_id and tender.company_id != current_user.company_id:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("Bạn không có quyền xem phân tích gói thầu của công ty khác")

    req_rows = (
        await session.execute(
            text(
                "SELECT id, req_code, canonical_key, section, content, requirement_type, "
                "max_score, source_page, source_document "
                "FROM extracted_requirements WHERE tender_id = :tid "
                "ORDER BY req_code ASC, source_page ASC NULLS LAST"
            ),
            {"tid": str(tender_id)},
        )
    ).fetchall()

    ev_rows = (
        await session.execute(
            text(
                "SELECT m.requirement_id, m.capability_type, m.capability_id, "
                "m.keyword_score, m.semantic_score, m.llm_score, m.final_score, m.explanation "
                "FROM evidence_matches m "
                "JOIN extracted_requirements r ON r.id = m.requirement_id "
                "WHERE r.tender_id = :tid ORDER BY m.final_score DESC"
            ),
            {"tid": str(tender_id)},
        )
    ).fetchall()

    ev_map: dict[str, list[dict]] = {}
    for e in ev_rows:
        ev_map.setdefault(str(e[0]), []).append({
            "capability_type": e[1],
            "capability_id": str(e[2]),
            "keyword_score": e[3],
            "semantic_score": e[4],
            "llm_score": e[5],
            "final_score": e[6],
            "explanation": e[7],
        })

    return {
        "tender_id": str(tender_id),
        "count": len(req_rows),
        "requirements": [
            {
                "id": str(r[0]),
                "req_code": r[1],
                "canonical_key": r[2],
                "section": r[3],
                "content": r[4],
                "requirement_type": r[5],
                "max_score": r[6],
                "source_page": r[7],
                "source_document": r[8],
                "evidence_matches": ev_map.get(str(r[0]), []),
            }
            for r in req_rows
        ],
    }
