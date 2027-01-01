"""
Relational persistence for HSMT scan outputs (`extracted_requirements` + `evidence_matches`).

Makes AI scan results queryable, auditable, and reusable across tenders by:
- req_code (TC-001...)
- canonical_key (BCTC_DTBQ, HD_TUONG_TU, NHAN_SU_CHU_CHOT, ...)
- exact evidence foreign ID + hybrid scores (keyword_score, semantic_score, llm_score, final_score)
"""
from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agents.shared.canonical_taxonomy import classify_requirement
from app.core.normalize import conclusion_is_fail, conclusion_is_pass

logger = logging.getLogger(__name__)


def _map_req_type(raw_type: str | None) -> str:
    t = (raw_type or "").lower()
    if any(k in t for k in ("điểm", "cham diem", "scored", "chấm")):
        return "SCORED"
    if any(k in t for k in ("ưu tiên", "preference", "khuyến khích")):
        return "PREFERENCE"
    return "MANDATORY"


def _conclusion_to_llm_score(conclusion: str | None) -> float:
    if conclusion_is_pass(conclusion):
        return 1.0
    if conclusion_is_fail(conclusion):
        return 0.0
    return 0.5


def _safe_uuid(val: Any) -> str | None:
    if not val:
        return None
    try:
        return str(uuid.UUID(str(val)))
    except (ValueError, TypeError):
        return None


def persist_analysis_tables(
    session: Session,
    tender_id: str,
    requirements: list[dict[str, Any]],
    matching_results: list[dict[str, Any]],
    source_document: str | None = None,
) -> tuple[int, int]:
    """
    Idempotently replace rows in `extracted_requirements` and `evidence_matches` for `tender_id`.
    Returns (requirements_saved, evidence_matches_saved).
    """
    tid = str(uuid.UUID(str(tender_id)))

    # Clear previous scan rows for this tender (idempotent re-analysis)
    session.execute(
        text(
            "DELETE FROM evidence_matches "
            "WHERE requirement_id IN (SELECT id FROM extracted_requirements WHERE tender_id = :tid)"
        ),
        {"tid": tid},
    )
    session.execute(
        text("DELETE FROM extracted_requirements WHERE tender_id = :tid"),
        {"tid": tid},
    )

    match_by_code: dict[str, dict[str, Any]] = {}
    for m in matching_results or []:
        rid = str(m.get("requirement_id") or "").strip()
        if rid:
            match_by_code[rid] = m

    req_saved = 0
    ev_saved = 0

    for req in requirements or []:
        raw_text = (req.get("raw_text") or "").strip()
        if not raw_text:
            continue

        req_code = str(req.get("id") or f"TC-{req_saved + 1:03d}")[:40]
        match_obj = match_by_code.get(req_code, {})
        cls_info = classify_requirement(raw_text, req.get("group"))
        canonical_key = str(match_obj.get("canonical_key") or cls_info["canonical_key"])[:80]

        max_score = req.get("max_score")
        try:
            max_score = float(max_score) if max_score is not None else None
        except (ValueError, TypeError):
            max_score = None

        src_page = req.get("source_page")
        try:
            src_page = int(src_page) if src_page is not None else None
        except (ValueError, TypeError):
            src_page = None

        new_req_id = str(uuid.uuid4())
        session.execute(
            text(
                "INSERT INTO extracted_requirements "
                "(id, tender_id, req_code, canonical_key, section, content, requirement_type, max_score, source_page, source_document) "
                "VALUES (:id, :tid, :req_code, :canonical_key, :section, :content, :req_type, :max_score, :source_page, :source_document)"
            ),
            {
                "id": new_req_id,
                "tid": tid,
                "req_code": req_code,
                "canonical_key": canonical_key,
                "section": (str(req.get("group") or ""))[:255] or None,
                "content": raw_text,
                "req_type": _map_req_type(req.get("type")),
                "max_score": max_score,
                "source_page": src_page,
                "source_document": (source_document or "")[:500] or None,
            },
        )
        req_saved += 1

        llm_score = _conclusion_to_llm_score(match_obj.get("conclusion"))
        explanation = match_obj.get("reasoning") or None
        matched_ev = match_obj.get("matched_evidence") or []

        for ev in matched_ev:
            cap_id = _safe_uuid(ev.get("source_id"))
            if not cap_id:
                continue
            sem_score = float(ev.get("semantic_score", ev.get("score", 0.0)) or 0.0)
            kw_score = float(ev.get("keyword_score", 0.0) or 0.0)
            final_score = float(ev.get("final_score", 0.70 * sem_score + 0.30 * kw_score) or 0.0)
            session.execute(
                text(
                    "INSERT INTO evidence_matches "
                    "(id, requirement_id, capability_type, capability_id, keyword_score, semantic_score, llm_score, final_score, explanation) "
                    "VALUES (:id, :req_id, :cap_type, :cap_id, :kw, :sem, :llm, :final, :expl)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "req_id": new_req_id,
                    "cap_type": str(ev.get("evidence_type") or "unknown")[:50],
                    "cap_id": cap_id,
                    "kw": round(kw_score, 4),
                    "sem": round(sem_score, 4),
                    "llm": round(llm_score, 4),
                    "final": round(final_score, 4),
                    "expl": explanation,
                },
            )
            ev_saved += 1

    logger.info(
        f"[persistence] Saved {req_saved} extracted_requirements & {ev_saved} evidence_matches for tender {tid}"
    )
    return req_saved, ev_saved
