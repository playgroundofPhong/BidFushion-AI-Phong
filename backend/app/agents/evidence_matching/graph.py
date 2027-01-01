"""
Stage 2: VERIFY — Đối chiếu yêu cầu HSMT với năng lực DN.

Sub-graph: index_capabilities → match_evidence → calculate_win
Input: requirements, company_id, tender info
Output: matching_results, matching_summary, win_probability
"""
from datetime import date
import json
import logging
import time
from typing import TypedDict

from langgraph.graph import StateGraph, END

from app.agents.shared.canonical_taxonomy import (
    classify_requirement,
    compute_final_score,
    compute_keyword_score,
)
from app.agents.shared.capability_indexer import index_capabilities, retrieve_evidence
from app.agents.shared.deterministic_checks import (
    compute_win_probability,
    detect_external_attachment,
    evaluate_financial_requirement,
)
from app.agents.shared.llm_client import call_llm_json
from app.core.normalize import conclusion_is_pass, conclusion_is_fail

logger = logging.getLogger(__name__)

# Thresholds tuned for Gemini `gemini-embedding-001` cosine similarity on Vietnamese E-HSMT text
MIN_SEMANTIC_SCORE = 0.45
MIN_FINAL_SCORE = 0.40


class VerifyState(TypedDict, total=False):
    # Input
    requirements: list[dict]
    company_id: str
    tender_title: str
    tender_code: str
    estimated_value: int
    procuring_entity: str
    capabilities: dict
    # Output
    capability_collection: str
    matching_results: list[dict]
    matching_summary: dict
    win_probability: dict
    # Meta
    errors: list[str]
    node_timings: dict


def node_index_capabilities(state: VerifyState) -> dict:
    """Embed company capabilities → Qdrant."""
    logger.info(f"[verify/index_capabilities] company={state['company_id']}")
    t0 = time.time()
    collection = index_capabilities(state["company_id"], state["capabilities"])
    return {
        "capability_collection": collection,
        "node_timings": {**state.get("node_timings", {}), "index_capabilities": round(time.time() - t0, 1)},
    }


def node_match_evidence(state: VerifyState) -> dict:
    """For each requirement: query Qdrant → LLM evaluate."""
    requirements = state.get("requirements", [])
    company_id = state["company_id"]
    logger.info(f"[verify/match_evidence] {len(requirements)} requirements")
    t0 = time.time()

    matching_results: list[dict] = []
    for req in requirements:
        req_text = req.get("raw_text", "")
        if not req_text:
            continue

        cls = classify_requirement(req_text, req.get("group"))
        canonical_key = cls["canonical_key"]
        allowed_types = cls["allowed_types"]
        seed_keywords = cls["keywords"]
        att_hint = detect_external_attachment(req_text) or {}

        # 1a) Evaluation / scoring methodology (post-opening price formula — NOT an HSNL capability criterion)
        if cls.get("evaluation_only"):
            matching_results.append({
                "requirement_id": req["id"],
                "canonical_key": canonical_key,
                "conclusion": "Chưa đủ căn cứ",
                "evidence_used": [],
                "matched_evidence": [],
                "reasoning": (
                    "Đây là phương pháp đánh giá/xếp hạng giá sau khi mở thầu — không phải "
                    "tiêu chí năng lực cần đối chiếu với HSNL."
                ),
                "gap": None,
                "source_page": req.get("source_page"),
                "source_bbox": req.get("source_bbox"),
                "category": req.get("group"),
                "type": req.get("type"),
                "raw_text": req_text,
                **att_hint,
            })
            continue

        # 1b) Pure legal declarations have no matching row in capability tables (prevents false LAN/BCTC matches)
        if cls["declaration_only"]:
            matching_results.append({
                "requirement_id": req["id"],
                "canonical_key": canonical_key,
                "conclusion": "Chưa đủ căn cứ",
                "evidence_used": [],
                "matched_evidence": [],
                "reasoning": (
                    "Tiêu chí thuộc nhóm cam kết/tư cách pháp lý — cần xác nhận theo E-BDL, "
                    "Đơn dự thầu hoặc tra cứu bên ngoài (hệ thống không ghép hợp đồng/BCTC không liên quan)."
                ),
                "gap": "Cần rà soát & xác nhận cam kết pháp lý trước khi nộp thầu.",
                "source_page": req.get("source_page"),
                "source_bbox": req.get("source_bbox"),
                "category": req.get("group"),
                "type": req.get("type"),
                "raw_text": req_text,
                **att_hint,
            })
            continue

        # 2) Hybrid retrieve: filter by allowed evidence_type + minimum semantic threshold
        #    Use wider recall for multi-item criteria (personnel/contracts/equipment) so key matches aren't dropped!
        wide_k = canonical_key in ("NHAN_SU_CHU_CHOT", "HD_TUONG_TU", "THIET_BI")
        raw_evidence = retrieve_evidence(
            company_id,
            req_text,
            top_k=10 if wide_k else 6,
            evidence_type_filter=allowed_types or None,
            score_threshold=MIN_SEMANTIC_SCORE,
        )

        # Fallback: if strict type filter found nothing, retry unfiltered at higher threshold
        if not raw_evidence and allowed_types:
            raw_evidence = retrieve_evidence(
                company_id,
                req_text,
                top_k=5,
                evidence_type_filter=None,
                score_threshold=0.58,
            )

        # 3) Compute hybrid score (0.70 semantic + 0.30 keyword/synonym) & rerank
        ranked: list[dict] = []
        for ev in raw_evidence:
            sem = float(ev.get("score", 0.0) or 0.0)
            kw = compute_keyword_score(req_text, f"{ev.get('source_name','')} {ev.get('text','')}", seed_keywords)
            fin = compute_final_score(sem, kw)
            if fin >= MIN_FINAL_SCORE:
                ranked.append({
                    **ev,
                    "semantic_score": sem,
                    "keyword_score": kw,
                    "final_score": fin,
                })
        ranked.sort(key=lambda x: x["final_score"], reverse=True)
        top_evidence = ranked[:8] if wide_k else ranked[:4]

        matched_ev_payload = [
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

        # 3b) Deterministic financial check (DTBQ / Tài sản ròng / Nguồn lực tài chính) — avoids LLM math errors
        fin_det = evaluate_financial_requirement(
            canonical_key,
            req_text,
            (state.get("capabilities") or {}).get("financials") or [],
        )
        if fin_det is not None:
            matching_results.append({
                "requirement_id": req["id"],
                "canonical_key": canonical_key,
                "conclusion": fin_det["conclusion"],
                "evidence_used": fin_det["evidence_used"],
                "matched_evidence": matched_ev_payload,
                "reasoning": fin_det["reasoning"],
                "gap": fin_det["gap"],
                "source_page": req.get("source_page"),
                "source_bbox": req.get("source_bbox"),
                "category": req.get("group"),
                "type": req.get("type"),
                "raw_text": req_text,
                **att_hint,
            })
            continue

        if not top_evidence:
            extra_att = (
                f" (Tiêu chí có dẫn chiếu tới tệp đính kèm ngoài: {att_hint['attachment_hint']})"
                if att_hint else ""
            )
            matching_results.append({
                "requirement_id": req["id"],
                "canonical_key": canonical_key,
                "conclusion": "Chưa đủ căn cứ",
                "evidence_used": [],
                "matched_evidence": [],
                "reasoning": (
                    f"Không tìm thấy bằng chứng đủ liên quan trong hồ sơ năng lực "
                    f"(ngưỡng semantic >= {MIN_SEMANTIC_SCORE}, hybrid >= {MIN_FINAL_SCORE}; nhóm: {canonical_key}).{extra_att}"
                ),
                "gap": (
                    f"Cần kiểm tra/upload thêm tệp đính kèm ({att_hint['attachment_hint']}) hoặc bổ sung minh chứng."
                    if att_hint else
                    "Cần bổ sung minh chứng phù hợp hoặc kiểm tra lại tên/mô tả trong hồ sơ năng lực."
                ),
                "source_page": req.get("source_page"),
                "source_bbox": req.get("source_bbox"),
                "category": req.get("group"),
                "type": req.get("type"),
                "raw_text": req_text,
                **att_hint,
            })
            continue

        evidence_text = "\n".join([
            f"- [{e['evidence_type']}] {e['source_name']} "
            f"(sim={e['semantic_score']:.2f}, kw={e['keyword_score']:.2f}, hybrid={e['final_score']:.2f}): {e['text']}"
            for e in top_evidence
        ])

        today_iso = date.today().isoformat()
        prompt = (
            f'HÔM NAY LÀ: {today_iso}. Luôn dùng ngày này để kiểm tra năm tài chính gần nhất và hạn hiệu lực chứng chỉ '
            f'(chứng chỉ có hạn < {today_iso} hoặc ghi "ĐÃ HẾT HẠN" là KHÔNG hợp lệ; BCTC năm <= {date.today().year - 1} là quá khứ hợp lệ). '
            f'Đánh giá DN có đáp ứng tiêu chí HSMT không. Chỉ kết luận "Đạt" khi bằng chứng TRỰC TIẾP chứng minh được tiêu chí (đúng loại, đúng số liệu/ngưỡng). '
            f'Với tiêu chí uy tín ("không có >=2 HĐ không hoàn thành do lỗi"), nếu danh sách HĐ đã cung cấp không có HĐ lỗi thì trả "Chưa đủ căn cứ" kèm lưu ý cần ký Mẫu 07 xác nhận (nhất quán toàn hệ thống). '
            f'Nếu bằng chứng chỉ liên quan gián tiếp hoặc thiếu thông tin, trả "Chưa đủ căn cứ". Trả JSON thuần:\n'
            f'{{"requirement_id":"{req["id"]}","conclusion":"Đạt|Không đạt|Chưa đủ căn cứ",'
            f'"evidence_used":["tên"],"reasoning":"giải thích","gap":null}}\n\n'
            f'TIÊU CHÍ ({canonical_key}): {req_text}\nLOẠI: {req.get("type","bắt buộc")}\n\n'
            f'BẰNG CHỨNG:\n{evidence_text}'
        )

        try:
            result = call_llm_json(prompt=prompt, model="V Flash", temperature=0, max_tokens=500, step="match_evidence")
            if not isinstance(result, dict):
                raise ValueError(f"Expected JSON object from LLM, got {type(result).__name__}")
            result.update({
                "canonical_key": canonical_key,
                "matched_evidence": matched_ev_payload,
                "source_page": req.get("source_page"),
                "source_bbox": req.get("source_bbox"),
                "category": req.get("group"),
                "type": req.get("type"),
                "raw_text": req_text,
                **att_hint,
            })
            matching_results.append(result)
        except Exception as e:
            matching_results.append({
                "requirement_id": req["id"],
                "canonical_key": canonical_key,
                "matched_evidence": [],
                "conclusion": "Chưa đủ căn cứ",
                "reasoning": f"Lỗi: {str(e)[:100]}",
                "evidence_used": [],
                "gap": None,
                "source_page": req.get("source_page"),
                "raw_text": req_text,
                "category": req.get("group"),
                "type": req.get("type"),
            })

    passed = sum(1 for m in matching_results if conclusion_is_pass(m.get("conclusion")))
    failed = sum(1 for m in matching_results if conclusion_is_fail(m.get("conclusion")))
    insufficient = len(matching_results) - passed - failed
    gaps = sum(1 for m in matching_results if m.get("gap"))

    summary = {"total": len(matching_results), "passed": passed, "failed": failed, "insufficient": insufficient, "gaps": gaps}
    logger.info(f"[verify/match_evidence] {passed} passed, {failed} failed, {gaps} gaps")

    return {
        "matching_results": matching_results,
        "matching_summary": summary,
        "node_timings": {**state.get("node_timings", {}), "match_evidence": round(time.time() - t0, 1)},
    }


def node_calculate_win(state: VerifyState) -> dict:
    """Deterministic scoring model for win probability (no arbitrary LLM % guesswork)."""
    logger.info("[verify/calculate_win]")
    t0 = time.time()
    matching_results = state.get("matching_results", [])
    win_result = compute_win_probability(matching_results, state.get("tender_title") or "")
    logger.info(f"[verify/calculate_win] win={win_result.get('win_probability')} basis={win_result.get('basis')}")
    return {
        "win_probability": win_result,
        "node_timings": {**state.get("node_timings", {}), "calculate_win": round(time.time() - t0, 1)},
    }


def build_verify_graph() -> StateGraph:
    graph = StateGraph(VerifyState)
    graph.add_node("index_capabilities", node_index_capabilities)
    graph.add_node("match_evidence", node_match_evidence)
    graph.add_node("calculate_win", node_calculate_win)
    graph.set_entry_point("index_capabilities")
    graph.add_edge("index_capabilities", "match_evidence")
    graph.add_edge("match_evidence", "calculate_win")
    graph.add_edge("calculate_win", END)
    return graph
