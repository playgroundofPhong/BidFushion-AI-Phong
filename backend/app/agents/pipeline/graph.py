"""
Main Pipeline Graph — composes Stage 1 (Understand) + Stage 2 (Verify).

Flow:
  load_data → [Stage 1: understand] → [Stage 2: verify] → save_results
                                                              ↓
                                                        handle_error (on failure)

Each stage is a sub-graph with its own typed state.
The main graph maps state between sub-graphs.
"""
import json
import logging
import sys
import tempfile
import time
from pathlib import Path

from langgraph.graph import StateGraph, END

from app.agents.pipeline.state import PipelineState

logger = logging.getLogger(__name__)


# ============================================================
# Node: load_data — fetch tender + PDF from DB/MinIO
# ============================================================

def node_load_data(state: PipelineState) -> dict:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.config import settings
    from app.core.storage import minio_client

    logger.info(f"[pipeline/load_data] tender={state['tender_id']}")
    t0 = time.time()

    engine = create_engine(
        settings.DATABASE_URL_SYNC.replace("postgresql://", "postgresql+psycopg2://"),
        echo=False,
    )
    try:
        with Session(engine) as session:
            row = session.execute(text(
                "SELECT title, tender_code, estimated_value, procuring_entity, company_id "
                "FROM tenders WHERE id = :id"
            ), {"id": state["tender_id"]}).fetchone()
            if not row:
                return {"errors": ["Tender not found"], "status": "error"}

            title, code, value, entity, company_id = row

            doc_rows = session.execute(text(
                "SELECT file_name, file_path, file_hash FROM tender_documents "
                "WHERE tender_id = :id AND content_type = 'application/pdf' "
                "ORDER BY created_at"
            ), {"id": state["tender_id"]}).fetchall()
            if not doc_rows:
                return {"errors": ["No PDF document"], "status": "error"}

            # Load capabilities
            capabilities = _load_capabilities(session, str(company_id))

            # Auto-detect reusable Stage 1 extraction cache (same tender OR same SHA-256 file_hash across tenders)
            reused_from = ""
            cached_stage1 = None
            if not state.get("force_refresh"):
                cached_stage1, reused_from = _find_cached_stage1(
                    session, state["tender_id"], [r[2] for r in doc_rows if r[2]]
                )

        work_dir = Path(tempfile.mkdtemp(prefix=f"bf_{state['tender_id'][:8]}_"))

        # Download PDFs only if Stage 1 must actually run
        pdf_files = []
        if cached_stage1:
            logger.info(
                f"[pipeline/load_data] Stage 1 CACHE HIT from tender={reused_from[:8]} "
                f"({len(cached_stage1.get('requirements', []))} reqs) — skipping PDF download & understand!"
            )
            for file_name, file_path, _fh in doc_rows:
                pdf_files.append({
                    "file_name": file_name,
                    "file_path": file_path,
                    "local_path": "",
                    "role": "hsmt",
                })
            return {
                "tender_title": title, "tender_code": code, "estimated_value": value,
                "procuring_entity": entity, "company_id": str(company_id),
                "pdf_path": "", "pdf_files": pdf_files,
                "work_dir": str(work_dir),
                "capabilities": capabilities,
                "toc": cached_stage1.get("toc", {}),
                "requirements": cached_stage1.get("requirements", []),
                "tender_info": cached_stage1.get("tender_info", {}),
                "cached_extraction": {
                    "documents_required": cached_stage1.get("documents_required", []),
                    "technical_specs": cached_stage1.get("technical_specs", []),
                    "commercial_terms": cached_stage1.get("commercial_terms", {}),
                },
                "stage1_reused_from": reused_from,
                "current_node": "load_data",
                "node_timings": {**state.get("node_timings", {}), "load_data": round(time.time() - t0, 1)},
            }

        for file_name, file_path, _fh in doc_rows:
            pdf_data = minio_client.download_file(file_path)
            local_path = work_dir / file_name
            local_path.write_bytes(pdf_data)
            pdf_files.append({
                "file_name": file_name,
                "file_path": file_path,
                "local_path": str(local_path),
            })

        # Route PDFs (single file → skip routing)
        from app.agents.shared.pdf_router import route_pdfs
        pdf_files = route_pdfs(pdf_files)

        # Primary PDF = first "hsmt" role file
        primary = next((p for p in pdf_files if p["role"] == "hsmt"), pdf_files[0])

        return {
            "tender_title": title, "tender_code": code, "estimated_value": value,
            "procuring_entity": entity, "company_id": str(company_id),
            "pdf_path": primary["local_path"], "pdf_files": pdf_files,
            "work_dir": str(work_dir),
            "capabilities": capabilities,
            "stage1_reused_from": "",
            "current_node": "load_data",
            "node_timings": {**state.get("node_timings", {}), "load_data": round(time.time() - t0, 1)},
        }
    finally:
        engine.dispose()


# ============================================================
# Node: run_understand — calls Stage 1 sub-graph
# ============================================================

def _update_progress(tender_id: str, current_node: str, step: int, total_steps: int = 8):
    """Update tender with current pipeline progress so frontend can poll it."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.config import settings

    engine = create_engine(
        settings.DATABASE_URL_SYNC.replace("postgresql://", "postgresql+psycopg2://"),
        echo=False,
    )
    try:
        with Session(engine) as session:
            progress = json.dumps({"current_node": current_node, "step": step, "total_steps": total_steps}, ensure_ascii=False)
            session.execute(text(
                "UPDATE tenders SET ai_analysis_result = :a, updated_at = now() WHERE id = :id"
            ), {"a": json.dumps({"status": "analyzing", "progress": {"current_node": current_node, "step": step, "total_steps": total_steps}}, ensure_ascii=False), "id": tender_id})
            session.commit()
    except Exception:
        pass
    finally:
        engine.dispose()


def _find_cached_stage1(session, tender_id: str, file_hashes: list[str]) -> tuple[dict | None, str]:
    """Return (ai_analysis_result_dict, source_tender_id) if reusable Stage 1 data exists."""
    from sqlalchemy import text

    # 1. Check current tender first
    row = session.execute(text(
        "SELECT id, ai_analysis_result FROM tenders WHERE id = :id"
    ), {"id": tender_id}).fetchone()
    if row and isinstance(row[1], dict) and row[1].get("status") == "completed" and row[1].get("requirements"):
        return row[1], str(row[0])

    # 2. Check any previously analyzed tender with identical SHA-256 PDF file_hash
    #    (check in Python to avoid json vs jsonb coercion issues across Postgres column types)
    for fh in file_hashes:
        if not fh:
            continue
        hits = session.execute(text(
            "SELECT t.id, t.ai_analysis_result FROM tenders t "
            "JOIN tender_documents td ON td.tender_id = t.id "
            "WHERE td.file_hash = :fh AND t.ai_analysis_result IS NOT NULL "
            "ORDER BY t.updated_at DESC LIMIT 5"
        ), {"fh": fh}).fetchall()
        for hid, hdata in hits:
            if isinstance(hdata, str):
                try:
                    hdata = json.loads(hdata)
                except Exception:
                    continue
            if isinstance(hdata, dict) and hdata.get("status") == "completed" and hdata.get("requirements"):
                return hdata, str(hid)

    return None, ""


def node_run_understand(state: PipelineState) -> dict:
    # Fast path: reuse Stage 1 cache without re-parsing PDF or calling LLM extraction
    if state.get("stage1_reused_from") and state.get("requirements"):
        t0 = time.time()
        reused = state["stage1_reused_from"]
        logger.info(
            f"[pipeline/run_understand] SKIPPED (reused Stage 1 from {reused[:8]}, "
            f"{len(state['requirements'])} reqs)"
        )
        tender_info = state.get("tender_info") or {}
        if tender_info:
            _update_tender_fields(state["tender_id"], tender_info)
        return {
            "current_node": "run_understand",
            "node_timings": {**state.get("node_timings", {}), "run_understand_total": round(time.time() - t0, 1)},
        }

    from app.agents.understanding.graph import build_understand_graph

    _update_progress(state["tender_id"], "extract_pdf", 1, 8)
    logger.info("[pipeline/run_understand]")
    t0 = time.time()

    pdf_files = state.get("pdf_files", [])
    all_requirements: list[dict] = []
    tender_info: dict = {}
    primary_sub_state: dict = {}

    for pdf in pdf_files:
        role = pdf.get("role", "hsmt")

        if role == "hsmt":
            # Main HSMT → full pipeline (PDF → TOC → requirements)
            logger.info(f"[understand] Processing HSMT: {pdf['file_name']}")
            sub_graph = build_understand_graph().compile()
            sub_state = sub_graph.invoke({
                "pdf_path": pdf["local_path"],
                "work_dir": state["work_dir"],
                "errors": [],
                "node_timings": {},
            })
            primary_sub_state = sub_state
            all_requirements.extend(sub_state.get("requirements", []))

        elif role == "thong_bao":
            # Thông báo mời thầu → extract tender metadata
            logger.info(f"[understand] Processing TBMT: {pdf['file_name']}")
            tender_info = _extract_tender_info(pdf["local_path"], state["work_dir"])

        elif role == "ky_thuat":
            # Yêu cầu kỹ thuật → extract as additional requirements
            logger.info(f"[understand] Processing KT: {pdf['file_name']}")
            sub_graph = build_understand_graph().compile()
            sub_state = sub_graph.invoke({
                "pdf_path": pdf["local_path"],
                "work_dir": state["work_dir"],
                "errors": [],
                "node_timings": {},
            })
            # Merge requirements, offset IDs to avoid collision
            kt_reqs = sub_state.get("requirements", [])
            offset = len(all_requirements)
            for i, req in enumerate(kt_reqs):
                req["id"] = f"KT-{offset + i + 1:03d}"
                req["group"] = req.get("group") or "Kỹ thuật"
            all_requirements.extend(kt_reqs)

        else:
            logger.info(f"[understand] Skipping: {pdf['file_name']} (role={role})")

    # Always extract tender info (Cover + Chapter II E-BDL) if not already done
    if not tender_info and primary_sub_state.get("markdown_path"):
        _update_progress(state["tender_id"], "extract_info", 3)
        logger.info("[understand] Extracting tender info from Cover + Chapter II (E-BDL)")
        tender_info = _extract_tender_info_from_markdown(
            primary_sub_state["markdown_path"],
            toc=primary_sub_state.get("toc"),
        )

    # Auto-fill tender fields in DB
    if tender_info:
        logger.info(f"[understand] Auto-fill tender fields: {list(k for k,v in tender_info.items() if v)}")
        _update_tender_fields(state["tender_id"], tender_info)

    return {
        "markdown_path": primary_sub_state.get("markdown_path"),
        "total_pages": primary_sub_state.get("total_pages"),
        "extraction_method": primary_sub_state.get("extraction_method"),
        "toc": primary_sub_state.get("toc"),
        "requirements": all_requirements,
        "tender_info": tender_info,
        "current_node": "run_understand",
        "node_timings": {**state.get("node_timings", {}), **primary_sub_state.get("node_timings", {}),
                         "run_understand_total": round(time.time() - t0, 1)},
    }


TENDER_INFO_PROMPT = (
    'Trích xuất thông tin chung của gói thầu từ TRANG BÌA và CHƯƠNG II (BẢNG DỮ LIỆU ĐẤU THẦU / E-BDL). '
    'CHỈ điền thông tin có thật trong văn bản, tuyệt đối KHÔNG bịa số. Trả JSON thuần:\n'
    '{"ten_goi_thau":"tên đầy đủ","ma_tbmt":"mã E-TBMT nếu có",'
    '"chu_dau_tu":"tên chủ đầu tư/bên mời thầu","dia_chi":"địa chỉ chủ đầu tư",'
    '"gia_tri_du_kien":0,"thoi_gian_nop":"YYYY-MM-DDTHH:MM:00+07:00 hoặc rỗng",'
    '"hinh_thuc":"đấu thầu rộng rãi/hạn chế/chào hàng cạnh tranh...",'
    '"phuong_thuc":"1 giai đoạn 1 túi hồ sơ/1 giai đoạn 2 túi hồ sơ...",'
    '"phuong_phap_danh_gia":"giá thấp nhất/giá đánh giá/kết hợp kỹ thuật và giá...",'
    '"nguon_von":"nguồn vốn","thoi_gian_thuc_hien":"mô tả gốc",'
    '"thoi_gian_thuc_hien_ngay":0,"thoi_gian_hieu_luc_ngay":0,'
    '"bao_dam_du_thau":0,"bao_hanh":"thời hạn bảo hành nếu có",'
    '"ebdl_pages":"vd: 20-35"}\n\n'
    'Số tiền (gia_tri_du_kien, bao_dam_du_thau) là số nguyên VND (0 nếu không ghi trực tiếp trong văn bản). '
    'Số ngày (thoi_gian_thuc_hien_ngay, thoi_gian_hieu_luc_ngay) là số nguyên (0 nếu không ghi).\n\n'
)


def _slice_cover_and_chapter2(md_text: str, toc: dict | None = None) -> tuple[str, str]:
    """Return (combined_text, page_note) with Cover (p.1-2) + Chapter II (E-BDL)."""
    import re

    pages = md_text.split("# Trang ")
    if len(pages) <= 2:
        return md_text[:30000], "raw_head"

    # Always include cover pages 1-2
    cover_parts = [f"# Trang {p}" for p in pages[1:3]]

    # Find Chapter II (E-BDL) page range via TOC first
    ch2_pages: list[int] = []
    if isinstance(toc, dict):
        for sec in toc.get("cau_truc") or []:
            ten = (sec.get("ten") or "").lower()
            vt = (sec.get("ten_viet_tat") or "").lower()
            if ("chương ii" in ten and "chương iii" not in ten) or "bảng dữ liệu" in ten or vt in ("bdl", "e-bdl"):
                start = int(sec.get("trang_bat_dau") or 1)
                end = int(sec.get("trang_ket_thuc") or start + 10)
                ch2_pages = list(range(max(1, start), min(len(pages), end + 1)))
                break

    # Fallback: detect Chapter II pages directly from markdown text
    if not ch2_pages:
        start_idx = None
        end_idx = None
        for idx in range(1, len(pages)):
            head = pages[idx][:1200].lower()
            if start_idx is None and ("bảng dữ liệu đấu thầu" in head or re.search(r"chương\s+ii\b(?!i)", head)):
                if idx >= 3 or "bảng dữ liệu đấu thầu" in head:
                    start_idx = idx
                    continue
            if start_idx is not None and (re.search(r"chương\s+iii\b", head) or "tiêu chuẩn đánh giá" in head[:400]):
                end_idx = max(start_idx, idx - 1)
                break
        if start_idx is not None:
            if end_idx is None:
                end_idx = min(len(pages) - 1, start_idx + 12)
            ch2_pages = list(range(start_idx, end_idx + 1))

    if not ch2_pages:
        ch2_pages = list(range(3, min(len(pages), 12)))
        page_note = f"cover+fallback({ch2_pages[0]}-{ch2_pages[-1]})"
    else:
        page_note = f"cover+ch2({ch2_pages[0]}-{ch2_pages[-1]})"

    body_parts = []
    for pnum in ch2_pages:
        if 1 <= pnum < len(pages):
            body_parts.append(f"# Trang {pages[pnum]}")

    combined = "\n".join(cover_parts + ["\n--- CHƯƠNG II: BẢNG DỮ LIỆU ĐẤU THẦU (E-BDL) ---\n"] + body_parts)
    return combined[:45000], page_note


def _extract_tender_info_from_markdown(markdown_path: str, toc: dict | None = None) -> dict:
    """Extract general tender info from Cover pages + Chapter II (Bảng dữ liệu đấu thầu / E-BDL)."""
    from app.agents.shared.llm_client import call_llm_json

    try:
        md_text = Path(markdown_path).read_text(encoding="utf-8", errors="ignore")
        excerpt, page_note = _slice_cover_and_chapter2(md_text, toc=toc)
        result = call_llm_json(
            step="extract_toc",
            prompt=TENDER_INFO_PROMPT + f'NỘI DUNG ({page_note}):\n{excerpt}',
            max_tokens=4000,
            provider="gemini",
        )
        if not isinstance(result, dict):
            return {}
        result["ebdl_source"] = page_note
        logger.info(f"[extract_tender_info] Extracted ({page_note}): {list(result.keys())}")
        return result
    except Exception as e:
        logger.warning(f"[extract_tender_info] Failed: {e}")
        return {}


def _update_tender_fields(tender_id: str, info: dict):
    """Auto-fill tender DB fields from extracted info. Title + code always overwrite."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.config import settings

    updates = {}
    field_map = {
        "ten_goi_thau": "title",
        "chu_dau_tu": "procuring_entity",
        "dia_chi": "procuring_entity_address",
        "hinh_thuc": "procurement_method",
        "phuong_thuc": "selection_procedure",
        "phuong_phap_danh_gia": "evaluation_method",
        "nguon_von": "funding_source",
        "bao_hanh": "warranty_period",
        "ma_tbmt": "tender_code",
    }

    engine = create_engine(
        settings.DATABASE_URL_SYNC.replace("postgresql://", "postgresql+psycopg2://"),
        echo=False,
    )
    try:
        with Session(engine) as session:
            # Read current tender to only fill empty fields
            row = session.execute(text(
                "SELECT title, tender_code, estimated_value, procuring_entity, procuring_entity_address, "
                "submission_deadline, bid_security_amount, procurement_method, selection_procedure, "
                "evaluation_method, funding_source, validity_period_days, contract_duration_days, warranty_period "
                "FROM tenders WHERE id = :id"
            ), {"id": tender_id}).fetchone()
            if not row:
                return

            current = dict(zip(
                ["title", "tender_code", "estimated_value", "procuring_entity", "procuring_entity_address",
                 "submission_deadline", "bid_security_amount", "procurement_method", "selection_procedure",
                 "evaluation_method", "funding_source", "validity_period_days", "contract_duration_days", "warranty_period"],
                row,
            ))

            set_clauses = []
            params = {"id": tender_id}

            # Column length limits matching app/models/tender.py
            max_lengths = {
                "title": 500,
                "tender_code": 100,
                "procuring_entity": 500,
                "procuring_entity_address": 500,
                "procurement_method": 100,
                "selection_procedure": 100,
                "evaluation_method": 100,
                "funding_source": 255,
                "warranty_period": 100,
            }

            # Only overwrite tender_code unconditionally; for title, keep longer descriptive title
            always_overwrite = {"tender_code"}

            for info_key, db_field in field_map.items():
                val = info.get(info_key)
                if not val or not str(val).strip():
                    continue
                clean_val = str(val).strip()[:max_lengths.get(db_field, 100)]
                cur_val = current.get(db_field)
                should_update = (
                    db_field in always_overwrite
                    or not cur_val
                    or (db_field == "title" and len(clean_val) > len(str(cur_val)))
                )
                if should_update:
                    set_clauses.append(f"{db_field} = :{db_field}")
                    params[db_field] = clean_val

            # Numeric & date fields
            # Convert '3 năm' / '12 tháng' in thoi_gian_thuc_hien if thoi_gian_thuc_hien_ngay is 0
            if not info.get("thoi_gian_thuc_hien_ngay") and info.get("thoi_gian_thuc_hien"):
                import re as _re
                dur_txt = str(info["thoi_gian_thuc_hien"]).lower()
                m_y = _re.search(r"(\d+)\s*năm", dur_txt)
                m_m = _re.search(r"(\d+)\s*tháng", dur_txt)
                if m_y:
                    info["thoi_gian_thuc_hien_ngay"] = int(m_y.group(1)) * 365
                elif m_m:
                    info["thoi_gian_thuc_hien_ngay"] = int(m_m.group(1)) * 30

            for src_key, col_name in (
                ("gia_tri_du_kien", "estimated_value"),
                ("bao_dam_du_thau", "bid_security_amount"),
                ("thoi_gian_hieu_luc_ngay", "validity_period_days"),
                ("thoi_gian_thuc_hien_ngay", "contract_duration_days"),
            ):
                val = info.get(src_key)
                if val and not current.get(col_name) and isinstance(val, (int, float)) and val > 0:
                    set_clauses.append(f"{col_name} = :{col_name}")
                    params[col_name] = int(val)

            dl = info.get("thoi_gian_nop")
            if dl and not current.get("submission_deadline"):
                try:
                    from datetime import datetime
                    parsed = datetime.fromisoformat(str(dl).strip().replace("Z", "+00:00"))
                    set_clauses.append("submission_deadline = :submission_deadline")
                    params["submission_deadline"] = parsed
                except Exception:
                    pass

            if set_clauses:
                sql = f"UPDATE tenders SET {', '.join(set_clauses)}, updated_at = now() WHERE id = :id"
                session.execute(text(sql), params)
                session.commit()
                logger.info(f"[update_tender_fields] Updated: {', '.join(set_clauses)}")
    except Exception as e:
        logger.warning(f"[update_tender_fields] Failed: {e}")
    finally:
        engine.dispose()


# ============================================================
# Node: run_verify — calls Stage 2 sub-graph
# ============================================================

def node_run_verify(state: PipelineState) -> dict:
    from app.agents.evidence_matching.graph import build_verify_graph

    # Skip verify if no requirements extracted
    if not state.get("requirements"):
        logger.warning("[pipeline/run_verify] SKIPPED — 0 requirements extracted")
        return {
            "matching_results": [],
            "matching_summary": {"total": 0, "passed": 0, "failed": 0, "insufficient": 0, "gaps": 0},
            "win_probability": {"win_probability": None, "reasoning": "Không trích xuất được tiêu chí đánh giá từ HSMT"},
            "current_node": "run_verify",
            "node_timings": {**state.get("node_timings", {}), "run_verify_total": 0},
        }

    _update_progress(state["tender_id"], "match_evidence", 5, 8)
    logger.info("[pipeline/run_verify]")
    t0 = time.time()

    sub_graph = build_verify_graph().compile()
    sub_state = sub_graph.invoke({
        "requirements": state.get("requirements", []),
        "company_id": state["company_id"],
        "capabilities": state.get("capabilities", {}),
        "tender_title": state.get("tender_title", ""),
        "tender_code": state.get("tender_code", ""),
        "estimated_value": state.get("estimated_value", 0),
        "procuring_entity": state.get("procuring_entity", ""),
        "errors": [],
        "node_timings": {},
    })

    return {
        "capability_collection": sub_state.get("capability_collection"),
        "matching_results": sub_state.get("matching_results", []),
        "matching_summary": sub_state.get("matching_summary", {}),
        "win_probability": sub_state.get("win_probability", {}),
        "current_node": "run_verify",
        "node_timings": {**state.get("node_timings", {}), **sub_state.get("node_timings", {}),
                         "run_verify_total": round(time.time() - t0, 1)},
    }


# ============================================================
# Node: save_results — persist to DB
# ============================================================

def node_save_results(state: PipelineState) -> dict:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.config import settings
    from app.agents.shared.cost_tracker import get_tracker

    logger.info("[pipeline/save_results]")
    t0 = time.time()

    cost_summary = get_tracker().summary()
    win_prob = state.get("win_probability", {})

    # PDF routing info
    pdf_routing = []
    for pdf in state.get("pdf_files", []):
        pdf_routing.append({"file_name": pdf["file_name"], "role": pdf.get("role", "hsmt")})

    # Load full extraction if available; fall back to cached_extraction when Stage 1 was reused
    extraction = {}
    work_dir = state.get("work_dir", "")
    md_path = state.get("markdown_path", "")
    if work_dir and md_path:
        from app.agents.shared.requirement_extractor import get_full_extraction
        extraction = get_full_extraction(md_path, work_dir)
    if not extraction and state.get("cached_extraction"):
        extraction = state["cached_extraction"]

    analysis_result = {
        "status": "completed",
        "stage1_reused_from": state.get("stage1_reused_from") or None,
        "pdf_routing": pdf_routing,
        "tender_info": state.get("tender_info", {}),
        "toc": state.get("toc", {}),
        "requirements": state.get("requirements", []),
        "documents_required": extraction.get("documents_required", []),
        "technical_specs": extraction.get("technical_specs", []),
        "commercial_terms": extraction.get("commercial_terms", {}),
        "matching": {
            "matching_results": state.get("matching_results", []),
            "summary": state.get("matching_summary", {}),
        },
        "win_probability": win_prob,
        "cost": cost_summary,
        "node_timings": state.get("node_timings", {}),
    }

    engine = create_engine(
        settings.DATABASE_URL_SYNC.replace("postgresql://", "postgresql+psycopg2://"),
        echo=False,
    )
    try:
        with Session(engine) as session:
            session.execute(text(
                "UPDATE tenders SET status = :s, ai_analysis_result = :a, "
                "win_probability = :wp, win_probability_basis = :wpb, updated_at = now() "
                "WHERE id = :id"
            ), {
                "s": "ANALYZED",
                "a": json.dumps(analysis_result, ensure_ascii=False, default=str),
                "wp": win_prob.get("win_probability"),
                "wpb": win_prob.get("basis") or win_prob.get("confidence_level", "scoring_model"),
                "id": state["tender_id"],
            })

            # Persist normalized reusable rows into extracted_requirements + evidence_matches
            from app.agents.shared.persistence import persist_analysis_tables
            primary_doc = (state.get("pdf_files") or [{}])[0].get("file_name")
            persist_analysis_tables(
                session=session,
                tender_id=state["tender_id"],
                requirements=state.get("requirements", []),
                matching_results=state.get("matching_results", []),
                source_document=primary_doc or state.get("file_name") or state.get("pdf_file_name"),
            )
            session.commit()
    finally:
        engine.dispose()

    logger.info(f"[pipeline/save_results] DONE — "
                f"{len(state.get('requirements',[]))} reqs, "
                f"win={win_prob.get('win_probability')}, "
                f"cost=${cost_summary.get('total_cost_usd',0):.4f}")

    return {
        "cost": cost_summary, "status": "completed",
        "node_timings": {**state.get("node_timings", {}), "save_results": round(time.time() - t0, 1)},
    }


# ============================================================
# Node: handle_error
# ============================================================

def node_handle_error(state: PipelineState) -> dict:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.config import settings

    errors = state.get("errors", [])
    logger.error(f"[pipeline/handle_error] {errors}")

    engine = create_engine(
        settings.DATABASE_URL_SYNC.replace("postgresql://", "postgresql+psycopg2://"),
        echo=False,
    )
    try:
        with Session(engine) as session:
            session.execute(text(
                "UPDATE tenders SET status = 'OPEN', "
                "ai_analysis_result = :a, updated_at = now() WHERE id = :id"
            ), {
                "a": json.dumps({"status": "error", "errors": errors}, ensure_ascii=False),
                "id": state["tender_id"],
            })
            session.commit()
    finally:
        engine.dispose()

    return {"status": "error"}


# ============================================================
# Routing
# ============================================================

def should_continue(state: PipelineState) -> str:
    if state.get("errors"):
        return "handle_error"
    return "continue"


# ============================================================
# Build main graph
# ============================================================

def build_pipeline_graph() -> StateGraph:
    """
    Main pipeline graph:
      load_data → run_understand → run_verify → save_results
                                                      ↓
                                                handle_error
    """
    graph = StateGraph(PipelineState)

    graph.add_node("load_data", node_load_data)
    graph.add_node("run_understand", node_run_understand)
    graph.add_node("run_verify", node_run_verify)
    graph.add_node("save_results", node_save_results)
    graph.add_node("handle_error", node_handle_error)

    graph.set_entry_point("load_data")
    graph.add_conditional_edges("load_data", should_continue, {
        "continue": "run_understand",
        "handle_error": "handle_error",
    })
    graph.add_edge("run_understand", "run_verify")
    graph.add_edge("run_verify", "save_results")
    graph.add_edge("save_results", END)
    graph.add_edge("handle_error", END)

    return graph


# ============================================================
# Runner — entry point called from API
# ============================================================

def run_analysis(tender_id: str, force_refresh: bool = False):
    """Run analysis pipeline (auto-reuses Stage 1 cache unless force_refresh=True). Called from background thread."""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s',
                        stream=sys.stderr, force=True)

    from app.agents.shared.cost_tracker import reset_tracker
    reset_tracker()

    logger.info(f"Pipeline STARTED (LangGraph) — tender={tender_id}, force_refresh={force_refresh}")

    graph = build_pipeline_graph()
    compiled = graph.compile()

    try:
        final_state = compiled.invoke({
            "tender_id": tender_id,
            "force_refresh": force_refresh,
            "errors": [],
            "status": "running",
            "node_timings": {},
        })
        logger.info(f"Pipeline COMPLETE — status={final_state.get('status')}, "
                     f"timings={final_state.get('node_timings')}")
    except Exception as e:
        logger.error(f"Pipeline CRASHED — {e}", exc_info=True)
        node_handle_error({"tender_id": tender_id, "errors": [str(e)]})


# ============================================================
# Helper
# ============================================================

def _load_capabilities(session, company_id: str) -> dict:
    from sqlalchemy import text

    def q(table: str) -> list[dict]:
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
        "company": company, "contracts": q("contracts"), "personnel": q("personnel"),
        "financials": q("financials"), "certifications": q("certifications"),
        "partners": q("partners"), "equipment": q("equipment"),
    }
