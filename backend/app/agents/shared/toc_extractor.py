"""
Node 1: TOC Extraction — Phát hiện cấu trúc HSMT.

Gửi heading scan toàn bộ file (không chỉ 10 trang đầu) để detect đúng
Chương I-VIII + page ranges. Luôn dùng Gemini (context lớn).

Output: JSON file chứa mục lục + page ranges + priority levels.
"""
import json
import logging
import re
from pathlib import Path

from app.agents.shared.llm_client import call_llm_json

logger = logging.getLogger(__name__)

TOC_EXTRACTION_PROMPT = """Bạn là AI đọc hiểu hồ sơ mời thầu (HSMT) Việt Nam.

Dưới đây là NỘI DUNG HSMT (có thể toàn bộ hoặc bản tóm tắt heading). Nhiệm vụ:

1. Xác định CẤU TRÚC CHƯƠNG/PHẦN của HSMT.
2. HSMT Việt Nam thường có cấu trúc:
   - Chương I: Chỉ dẫn nhà thầu (E-CDNT)
   - Chương II: Bảng dữ liệu đấu thầu (E-BDL)
   - Chương III: Tiêu chuẩn đánh giá HSDT (TCDG) ← QUAN TRỌNG NHẤT
   - Chương IV: Biểu mẫu mời thầu và dự thầu
   - Chương V: Yêu cầu kỹ thuật / Điều khoản tham chiếu (TOR)
   - Chương VI-VIII: Điều kiện hợp đồng
3. Với mỗi chương, xác định trang bắt đầu và kết thúc CHÍNH XÁC dựa trên `# Trang N`.
4. Mức ưu tiên:
   - "P0" = Chương III (TCDG) + Chương II (BDL) — đọc đầu tiên
   - "P1" = Chương V (Yêu cầu KT) + Chương I (CDNT)
   - "P2" = Chương IV (Biểu mẫu), Chương VI-VIII (Hợp đồng)

Trả về JSON (không markdown):
{
  "co_muc_luc": true/false,
  "trang_muc_luc": số trang chứa mục lục (null nếu không có),
  "tong_so_trang": tổng số trang,
  "cau_truc": [
    {
      "stt": 1,
      "ten": "Chương III: Tiêu chuẩn đánh giá HSDT",
      "ten_viet_tat": "TCDG",
      "trang_bat_dau": 26,
      "trang_ket_thuc": 43,
      "muc_do": "P0",
      "vai_tro": "Tiêu chuẩn đánh giá: hợp lệ, kỹ thuật, tài chính",
      "chua": ["tính hợp lệ", "đánh giá kỹ thuật", "đánh giá tài chính"]
    }
  ]
}

QUAN TRỌNG: Phải tìm đúng Chương III/TCDG — đây là phần tiêu chuẩn đánh giá thực sự, không phải phần chỉ dẫn chung (E-CDNT).

NỘI DUNG HSMT:
"""


def extract_toc(markdown_path: str, output_dir: str | None = None) -> dict:
    """
    Phát hiện cấu trúc HSMT bằng Gemini.

    Strategy:
    - File nhỏ (≤80K chars): gửi full
    - File lớn: gửi heading scan (trang đầu + tất cả dòng heading)

    Luôn dùng Gemini (provider=gemini) vì cần context lớn + chính xác.
    """
    md_path = Path(markdown_path)
    content = md_path.read_text(encoding="utf-8")
    total_chars = len(content)

    pages = content.split("# Trang ")
    total_pages_in_md = len(pages) - 1

    # Build input for LLM
    if total_chars <= 80_000:
        # Small file: send full
        toc_input = content
        logger.info(f"TOC extraction: sending FULL {total_pages_in_md} pages ({total_chars:,} chars)")
    else:
        # Large file: send heading scan — first 10 pages + all headings from rest
        toc_input = _build_heading_scan(pages)
        logger.info(f"TOC extraction: heading scan {total_pages_in_md} pages ({len(toc_input):,} chars)")

    # Always use Gemini for TOC (need accuracy + large context)
    prompt = TOC_EXTRACTION_PROMPT + toc_input
    toc_data = call_llm_json(
        prompt=prompt,
        model="V Flash",
        temperature=0,
        max_tokens=16000,
        provider="gemini",  # Force Gemini, not SmartBot
    )

    # Enrich with actual page count
    if isinstance(toc_data, dict):
        toc_data["tong_so_trang_thuc"] = total_pages_in_md

    # Save toc.json
    out_dir = Path(output_dir) if output_dir else md_path.parent
    toc_path = out_dir / (md_path.stem + "_toc.json")
    toc_path.write_text(json.dumps(toc_data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(f"TOC saved: {toc_path} ({len(toc_data.get('cau_truc', []))} sections)")

    return toc_data


def _build_heading_scan(pages: list[str]) -> str:
    """Build a compact representation: first 10 pages full + headings from rest."""
    parts = []

    # First 10 pages: full content
    for page in pages[1:11]:
        parts.append(f"# Trang {page}")

    # Remaining pages: only headings + page markers (trimmed to keep prompt compact & fast)
    for page in pages[11:]:
        lines = page.split("\n")
        page_header = f"# Trang {lines[0].strip()}" if lines else ""
        headings = []
        for line in lines[1:]:
            s = line.strip()
            if not s or s.startswith("|"):  # skip markdown table rows
                continue
            if s.startswith("#") or re.match(r'^(Chương|Mục|Phần|Điều|Bảng|CHƯƠNG|MỤC|PHẦN)\s', s):
                headings.append(s[:160])
        if headings or page_header:
            parts.append(page_header)
            parts.extend(headings[:5])  # Max 5 headings per page

    return "\n".join(parts)


def get_pages_for_priority(
    markdown_path: str,
    toc_data: dict,
    priority: str = "P0",
) -> str:
    """
    Lấy NỘI DUNG chỉ các trang thuộc mức ưu tiên nhất định.
    Dùng toc.json để biết cần đọc trang nào.

    Returns: Markdown text chỉ chứa các trang cần thiết
    """
    md_path = Path(markdown_path)
    content = md_path.read_text(encoding="utf-8")

    # Parse page ranges from TOC
    target_pages: set[int] = set()
    for section in toc_data.get("cau_truc", []):
        if section.get("muc_do") == priority:
            start = section.get("trang_bat_dau", 1)
            end = section.get("trang_ket_thuc", start + 5)
            target_pages.update(range(start, end + 1))

    if not target_pages:
        logger.warning(f"No pages found for priority {priority}")
        return ""

    logger.info(f"Loading {len(target_pages)} pages for {priority}: {sorted(target_pages)}")

    # Extract only target pages from markdown
    pages = content.split("# Trang ")
    selected = []
    for page in pages[1:]:  # Skip metadata
        try:
            page_num = int(page.split("\n")[0].strip())
            if page_num in target_pages:
                selected.append(f"# Trang {page}")
        except ValueError:
            continue

    result = "\n".join(selected)
    logger.info(f"Extracted {len(selected)} pages, {len(result)} chars for {priority}")
    return result


def get_pages_for_section(
    markdown_path: str,
    toc_data: dict,
    section_name: str,
) -> str:
    """
    Lấy nội dung một section cụ thể theo tên (fuzzy match).

    Returns: Markdown text của section đó
    """
    section_name_lower = section_name.lower()

    for section in toc_data.get("cau_truc", []):
        ten = (section.get("ten", "") or "").lower()
        viet_tat = (section.get("ten_viet_tat", "") or "").lower()

        if section_name_lower in ten or section_name_lower in viet_tat:
            return get_pages_for_priority(
                markdown_path,
                {"cau_truc": [section]},
                section.get("muc_do", "P0"),
            )

    logger.warning(f"Section '{section_name}' not found in TOC")
    return ""
