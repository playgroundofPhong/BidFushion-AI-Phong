"""
PDF Router: phân loại file PDF theo tên/nội dung để routing vào node phù hợp.

Roles:
- "hsmt": Hồ sơ mời thầu / Tiêu chuẩn đánh giá → extract requirements
- "thong_bao": Thông báo mời thầu → extract tender info (deadline, entity, etc.)
- "ky_thuat": Yêu cầu kỹ thuật → extract technical specs (merged into requirements)
- "other": Khác → skip hoặc generic extract

Nếu chỉ 1 file → mặc định "hsmt", bỏ qua routing.
Nếu nhiều file → classify bằng filename patterns, fallback SmartBot.
"""
import logging
import re

logger = logging.getLogger(__name__)

# Filename patterns → role mapping (checked in order, first match wins)
FILENAME_PATTERNS: list[tuple[str, str]] = [
    # HSMT / Tiêu chuẩn đánh giá
    (r"(?i)(tieu[_ ]chuan|TCDG|HSMT|ho[_ ]so[_ ]moi|E-HSMT|chuan[_ ]danh[_ ]gia|danh[_ ]gia[_ ]HSDT)", "hsmt"),
    # Thông báo mời thầu
    (r"(?i)(thong[_ ]bao|TBMT|moi[_ ]thau|thong_bao_moi)", "thong_bao"),
    # Yêu cầu kỹ thuật
    (r"(?i)(ky[_ ]thuat|YCKT|technical|spec|yeu[_ ]cau[_ ]ky)", "ky_thuat"),
    # Chương III thường là tiêu chuẩn đánh giá
    (r"(?i)(chuong[_ ]III|chuong[_ ]3|chapter[_ ]3)", "hsmt"),
    # Chương I/II thường là thông báo
    (r"(?i)(chuong[_ ]I[^I]|chuong[_ ]1[^0-9]|chapter[_ ]1)", "thong_bao"),
]


def classify_by_filename(file_name: str) -> str:
    """Classify PDF role by filename patterns."""
    for pattern, role in FILENAME_PATTERNS:
        if re.search(pattern, file_name):
            logger.info(f"[pdf_router] '{file_name}' → {role} (by filename)")
            return role
    return "unknown"


def classify_with_llm(file_name: str, first_page_text: str) -> str:
    """Classify PDF role using SmartBot/LLM when filename is ambiguous."""
    from app.agents.shared.llm_client import call_llm_json

    prompt = (
        f'Phân loại file PDF đấu thầu dựa trên tên file và nội dung trang đầu.\n'
        f'Trả JSON: {{"role":"hsmt|thong_bao|ky_thuat|other","reason":"..."}}\n\n'
        f'TÊN FILE: {file_name}\n\n'
        f'TRANG ĐẦU (500 ký tự đầu):\n{first_page_text[:500]}\n\n'
        f'Giải thích:\n'
        f'- hsmt: Hồ sơ mời thầu, tiêu chuẩn đánh giá HSDT, bảng chấm điểm\n'
        f'- thong_bao: Thông báo mời thầu, thông tin chung gói thầu, thời hạn nộp\n'
        f'- ky_thuat: Yêu cầu kỹ thuật, thông số thiết bị, giải pháp\n'
        f'- other: Không thuộc 3 loại trên'
    )

    try:
        result = call_llm_json(prompt=prompt, step="extract_toc", max_tokens=200)
        role = result.get("role", "other")
        if role in ("hsmt", "thong_bao", "ky_thuat", "other"):
            logger.info(f"[pdf_router] '{file_name}' → {role} (by LLM: {result.get('reason', '')[:50]})")
            return role
    except Exception as e:
        logger.warning(f"[pdf_router] LLM classify failed: {e}")

    return "other"


def route_pdfs(pdf_files: list[dict]) -> list[dict]:
    """
    Classify all PDFs and assign roles.

    Input: [{file_name, file_path, local_path}]
    Output: same list with 'role' field added.

    If only 1 file → role = "hsmt" (skip routing).
    """
    if len(pdf_files) == 1:
        pdf_files[0]["role"] = "hsmt"
        logger.info(f"[pdf_router] Single file → hsmt (skip routing)")
        return pdf_files

    logger.info(f"[pdf_router] Routing {len(pdf_files)} PDFs")

    for pdf in pdf_files:
        role = classify_by_filename(pdf["file_name"])
        if role == "unknown":
            # Try LLM classification with first page
            first_page = _extract_first_page(pdf["local_path"])
            role = classify_with_llm(pdf["file_name"], first_page)
        pdf["role"] = role

    # If no "hsmt" found, assign the largest file as hsmt
    hsmt_files = [p for p in pdf_files if p["role"] == "hsmt"]
    if not hsmt_files:
        import os
        pdf_files.sort(key=lambda p: os.path.getsize(p["local_path"]), reverse=True)
        pdf_files[0]["role"] = "hsmt"
        logger.info(f"[pdf_router] No hsmt found, assigned largest file: {pdf_files[0]['file_name']}")

    for pdf in pdf_files:
        logger.info(f"  {pdf['role']:12s} ← {pdf['file_name']}")

    return pdf_files


def _extract_first_page(pdf_path: str) -> str:
    """Extract text from first page of PDF for classification."""
    try:
        import fitz
        doc = fitz.open(pdf_path)
        if doc.page_count > 0:
            return doc[0].get_text("text")[:1000]
        return ""
    except Exception:
        return ""
