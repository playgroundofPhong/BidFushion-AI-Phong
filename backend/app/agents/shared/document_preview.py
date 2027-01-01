"""
Document Preview + AI Suggest + Validate

Mini-graph for activity file upload:
1. Extract preview (1-2 pages) — reuse pdf_pipeline router
2. AI suggest description + validate relevance
3. Return suggestion for user review

Supports: PDF (text/scanned), images (JPG/PNG), DOCX
"""
import logging
import time
from pathlib import Path

from app.agents.shared.llm_client import call_llm_json

logger = logging.getLogger(__name__)

SUGGEST_VALIDATE_PROMPT = """Bạn là AI hỗ trợ đấu thầu Việt Nam.

Tài liệu được upload để chứng minh tiêu chí:
  Tiêu chí: "{requirement_text}"
  Nhóm: {requirement_group}
  Tên file: {filename}

Nội dung 2 trang đầu:
{preview_text}

NHIỆM VỤ:
1. Xác định file có LIÊN QUAN đến tiêu chí không
2. Viết MÔ TẢ NĂNG LỰC (trả lời "DN CÓ GÌ?", không phải "LÀM GÌ?")
3. Trích xuất thông tin chính (số hiệu, ngày, giá trị...)

Trả JSON thuần:
{{
  "is_relevant": true/false,
  "relevance_reason": "tại sao phù hợp hoặc không",
  "mismatch_warning": null hoặc "cảnh báo cụ thể nếu file sai loại",
  "description": "mô tả năng lực ngắn gọn 1-2 câu",
  "document_type": "loại tài liệu (ĐKKD/HĐ/BCTC/CV/Chứng chỉ/Giải pháp KT/Cam kết/Khác)",
  "key_fields": {{
    "so_hieu": null,
    "ngay": null,
    "gia_tri": null,
    "to_chuc": null,
    "pham_vi": null
  }},
  "confidence": 0.0-1.0
}}"""


def extract_preview(file_path: str, max_pages: int = 2) -> str:
    """
    Extract text from first 1-2 pages. Auto-detect file type.
    Reuses pdf_pipeline router logic.
    """
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext in ('.jpg', '.jpeg', '.png', '.tiff', '.bmp'):
        return _extract_image_preview(file_path)

    if ext in ('.docx',):
        return _extract_docx_preview(file_path)

    if ext == '.pdf':
        return _extract_pdf_preview(file_path, max_pages)

    if ext in ('.txt', '.md', '.csv'):
        text = path.read_text(errors='ignore')
        return text[:3000]

    return f"(Không hỗ trợ định dạng {ext})"


def _extract_pdf_preview(file_path: str, max_pages: int = 2) -> str:
    """Extract from PDF — route text vs scanned."""
    from app.agents.shared.pdf_pipeline import detect_pdf_type
    import pymupdf

    pdf_type = detect_pdf_type(file_path)
    logger.info(f"[preview] PDF type={pdf_type}")

    if pdf_type == "text":
        doc = pymupdf.open(file_path)
        texts = []
        for i in range(min(max_pages, doc.page_count)):
            texts.append(doc[i].get_text("text"))
        doc.close()
        return "\n\n---\n\n".join(texts)[:3000]
    else:
        # Scanned → try VNPT OCR
        try:
            from app.agents.shared.vnpt_ocr import upload_file, ocr_scan
            upload_result = upload_file(file_path)
            ocr_result = ocr_scan(upload_result["hash"], upload_result["fileType"])
            # Extract text from OCR result
            texts = []
            for phrase in ocr_result.get("phrases", []):
                for cell in phrase.get("cells", []):
                    text = cell.get("text", "").strip()
                    if text:
                        texts.append(text)
            return " ".join(texts)[:3000]
        except Exception as e:
            logger.warning(f"[preview] VNPT OCR failed: {e}, trying PyMuPDF fallback")
            doc = pymupdf.open(file_path)
            texts = []
            for i in range(min(max_pages, doc.page_count)):
                texts.append(doc[i].get_text("text"))
            doc.close()
            result = "\n".join(texts).strip()
            return result[:3000] if result else "(Không đọc được nội dung — file scan không có text layer)"


def _extract_image_preview(file_path: str) -> str:
    """Extract text from image via VNPT OCR."""
    try:
        from app.agents.shared.vnpt_ocr import upload_file, ocr_scan
        upload_result = upload_file(file_path)
        ocr_result = ocr_scan(upload_result["hash"], upload_result["fileType"])
        texts = []
        for phrase in ocr_result.get("phrases", []):
            for cell in phrase.get("cells", []):
                text = cell.get("text", "").strip()
                if text:
                    texts.append(text)
        return " ".join(texts)[:3000]
    except Exception as e:
        logger.warning(f"[preview] Image OCR failed: {e}")
        return "(Không đọc được nội dung ảnh)"


def _extract_docx_preview(file_path: str) -> str:
    """Extract text from DOCX."""
    try:
        import zipfile
        import xml.etree.ElementTree as ET

        with zipfile.ZipFile(file_path) as z:
            with z.open("word/document.xml") as f:
                tree = ET.parse(f)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        texts = []
        for p in tree.findall(".//w:p", ns):
            runs = p.findall(".//w:r/w:t", ns)
            line = "".join(r.text or "" for r in runs)
            if line.strip():
                texts.append(line.strip())
        return "\n".join(texts[:50])[:3000]
    except Exception as e:
        logger.warning(f"[preview] DOCX extraction failed: {e}")
        return "(Không đọc được file DOCX)"


def suggest_and_validate(
    file_path: str,
    requirement_text: str,
    requirement_group: str = "",
) -> dict:
    """
    Full flow: extract preview → AI suggest + validate.
    Returns: {is_relevant, description, mismatch_warning, document_type, ...}
    """
    filename = Path(file_path).name
    logger.info(f"[suggest_validate] file={filename}, req={requirement_text[:40]}...")

    t0 = time.time()

    # Step 1: Extract preview
    preview_text = extract_preview(file_path, max_pages=2)
    logger.info(f"[suggest_validate] preview: {len(preview_text)} chars")

    if len(preview_text.strip()) < 20:
        return {
            "is_relevant": None,
            "relevance_reason": "Không đọc được nội dung file",
            "mismatch_warning": "Vui lòng nhập mô tả thủ công",
            "description": "",
            "document_type": "Khác",
            "key_fields": {},
            "confidence": 0,
            "preview_text": preview_text,
        }

    # Step 2: AI suggest + validate
    prompt = SUGGEST_VALIDATE_PROMPT.format(
        requirement_text=requirement_text,
        requirement_group=requirement_group,
        filename=filename,
        preview_text=preview_text,
    )

    try:
        result = call_llm_json(prompt=prompt, model="V Flash", temperature=0, max_tokens=600)
        result["preview_text"] = preview_text[:500]
        logger.info(f"[suggest_validate] relevant={result.get('is_relevant')}, "
                     f"type={result.get('document_type')}, {time.time()-t0:.1f}s")
        return result
    except Exception as e:
        logger.warning(f"[suggest_validate] LLM failed: {e}")
        return {
            "is_relevant": None,
            "relevance_reason": f"Lỗi AI: {str(e)[:100]}",
            "mismatch_warning": None,
            "description": "",
            "document_type": "Khác",
            "key_fields": {},
            "confidence": 0,
            "preview_text": preview_text[:500],
        }
