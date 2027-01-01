"""
Bóc tách toàn diện HSMT: tiêu chí đánh giá + hồ sơ cần nộp + yêu cầu KT + điều kiện TM.

Strategy:
- Nếu TOC có mục lục → target sections theo page ranges (tiết kiệm tokens)
- Nếu không có mục lục → scan full (prompt yêu cầu bóc 4 loại cùng lúc)
- File lớn > 400K chars → chia batch theo pages, merge + deduplicate

Output: {criteria, documents_required, technical_specs, commercial_terms}
"""
import json
import logging
import re
from pathlib import Path

from app.agents.shared.llm_client import call_llm_json
from app.agents.shared.toc_extractor import get_pages_for_priority, get_pages_for_section

logger = logging.getLogger(__name__)

MAX_CHARS_PER_CALL = 400_000
OVERLAP_PAGES = 2

# ─── Prompts ──────────────────────────────────────────────

CRITERIA_PROMPT = """Bạn là AI chuyên phân tích hồ sơ mời thầu (HSMT) Việt Nam.

## NHIỆM VỤ
Đọc văn bản HSMT và trích xuất TẤT CẢ tiêu chí đánh giá nhà thầu.
Bao gồm: tính hợp lệ, năng lực kinh nghiệm, năng lực tài chính, kỹ thuật.

## YÊU CẦU QUAN TRỌNG VỀ raw_text
- raw_text phải LẤY NGUYÊN VĂN từ HSMT, CÀNG CHI TIẾT CÀNG TỐT
- KHÔNG tóm tắt, KHÔNG rút gọn — giữ nguyên nội dung gốc
- Nếu tiêu chí dài nhiều dòng → lấy đầy đủ cả đoạn
- Bao gồm: điều kiện cụ thể, con số, ngưỡng, thời hạn, ngoại lệ
- VD tốt: "Nhà thầu phải có ít nhất 02 hợp đồng tương tự về cung cấp thiết bị CNTT có giá trị mỗi hợp đồng từ 10 tỷ VND trở lên, đã hoàn thành trong vòng 05 năm gần nhất (tính từ ngày 01/01/2020 đến thời điểm đóng thầu)"
- VD xấu: "Có hợp đồng tương tự"

## QUY TẮC TỔ CHỨC TIÊU CHÍ TỪ BẢNG CHẤM ĐIỂM
Khi HSMT có BẢNG CHẤM ĐIỂM (STT, Nội dung, Điểm tối đa, Thang điểm):
- NHÓM các dòng con liên quan thành 1 tiêu chí CÓ Ý NGHĨA
- Mỗi tiêu chí phải là 1 đoạn văn tổng hợp đầy đủ, bao gồm cả tiêu chí con và thang điểm
- KHÔNG liệt kê từng dòng con lẻ tẻ vô nghĩa (VD: chỉ "Bằng cấp" hoặc chỉ "Trình độ tiếng Anh")

VD tốt — nhóm nhân sự chủ chốt thành 1 tiêu chí:
raw_text: "Nhân sự chủ chốt: Điểm tối đa 50 điểm, mức điểm yêu cầu tối thiểu 35 điểm. Bao gồm: 4.1 Chủ nhiệm lập dự án (1 người - 15 điểm, yêu cầu bắt buộc trình độ tối thiểu kỹ sư kinh tế năng lượng, chấm điểm: bằng cấp tối đa 3 điểm, kinh nghiệm tư vấn tính toán giá điện tối đa 4 điểm, kinh nghiệm làm việc với chủ đầu tư nước ngoài tối đa 3 điểm, kinh nghiệm đảm nhận vị trí tương tự tối đa 3 điểm, trình độ tiếng Anh tối đa 2 điểm); 4.2 Tư vấn chính (3 người - 15 điểm); 4.3 Chuyên gia tư vấn quốc tế chính (1 người - 10 điểm); 4.4 Chuyên gia tư vấn quốc tế khác (2 người - 5 điểm); 4.5 Chuyên gia tư vấn khác (6 người - 5 điểm)."

VD tốt — nhóm giải pháp thành 1 tiêu chí:
raw_text: "Giải pháp và phương pháp luận: Điểm tối đa 30 điểm, mức điểm yêu cầu tối thiểu 20 điểm. Bao gồm: 3.1 Giải pháp (5 điểm): 3.1.1 Am hiểu chung về phạm vi, qui mô gói thầu (2 điểm - Mô tả đầy đủ 100% = 2 điểm, không rõ ràng 50% = 1 điểm, không thể hiện 0% = 0 điểm); 3.1.2 Đề xuất kỹ thuật mô tả thông số đầu vào (2 điểm); 3.1.3 Khảo sát, điều tra thu thập số liệu (1 điểm). 3.2 Phương pháp luận (25 điểm): ..."

VD xấu — tách quá nhỏ: "Bằng cấp" (3 điểm) → vô nghĩa khi đứng 1 mình
VD xấu — gộp quá chung: "Giải pháp và phương pháp luận" → thiếu chi tiết thang điểm

## PHÂN LOẠI
- group: "Tư cách" | "Năng lực" | "Tài chính" | "Kỹ thuật"
- type: "bắt buộc" (đạt/không đạt) | "chấm điểm" (có max_score)

## TRÍCH XUẤT THAM SỐ
- min_count: số lượng tối thiểu (VD: "ít nhất 02 hợp đồng" → 2)
- min_value: giá trị tối thiểu VND
- time_window_years: khoảng thời gian (VD: "5 năm gần nhất" → 5)
- certification: tên chứng chỉ cần có
- max_score: điểm tối đa (cho tiêu chí chấm điểm)
- scope: phạm vi yêu cầu

## QUY TẮC TRUY VẾT
- source_page: lấy từ `<!-- bbox:[...] p:N -->` hoặc `# Trang N`
- source_section: E-BDL / E-CDNT / TCDG / E-YCKT / E-HĐ

## OUTPUT — JSON array:
[{"id":"TC-001","raw_text":"nguyên văn ĐẦY ĐỦ CHI TIẾT từ HSMT","group":"Năng lực","type":"bắt buộc",
  "max_score":null,"parsed_params":{"min_count":2,"min_value":10000000000,"time_window_years":5,
  "certification":null,"scope":"cung cấp thiết bị CNTT"},"source_page":21,"source_bbox":null,
  "source_section":"TCDG","confidence":0.95,"ambiguity":null}]

Trích xuất ĐẦY ĐỦ, không bỏ sót. raw_text phải chi tiết để so khớp với hồ sơ năng lực doanh nghiệp.

## NỘI DUNG HSMT:
"""

DOCUMENTS_PROMPT = """Bạn là AI chuyên phân tích hồ sơ mời thầu (HSMT) Việt Nam.

## NHIỆM VỤ
Trích xuất DANH MỤC TÀI LIỆU nhà thầu phải chuẩn bị và nộp trong HSDT.

## CẦN TÌM
- Đơn dự thầu (theo mẫu nào)
- Thỏa thuận liên danh (nếu có)
- Bảo lãnh dự thầu (giá trị, thời hạn, hình thức)
- Giấy CN ĐKKD, MST
- BCTC kiểm toán (bao nhiêu năm)
- Biên bản nghiệm thu HĐ tương tự
- Bảng giá chi tiết
- Giải pháp kỹ thuật / đề xuất kỹ thuật
- CV nhân sự chủ chốt
- Cam kết bảo hành
- Chứng chỉ, giấy phép
- Các biểu mẫu theo yêu cầu

## OUTPUT — JSON array:
[{"id":"HS-001","document_name":"Đơn dự thầu","description":"Theo mẫu BM-01",
  "is_mandatory":true,"template_ref":"Mẫu số 01, Chương IV",
  "notes":"Phải có chữ ký và đóng dấu","source_page":5}]

## NỘI DUNG HSMT:
"""

TECHNICAL_PROMPT = """Bạn là AI chuyên phân tích hồ sơ mời thầu (HSMT) Việt Nam.

## NHIỆM VỤ
Trích xuất YÊU CẦU KỸ THUẬT chính từ HSMT. Tập trung vào:
- Thông số thiết bị (tên, số lượng, specs tối thiểu)
- Giải pháp triển khai yêu cầu
- Nhân sự dự án yêu cầu (vị trí, trình độ, kinh nghiệm)
- Tiến độ thực hiện

## OUTPUT — JSON array:
[{"id":"KT-001","category":"Thiết bị","item_name":"Switch Layer 3",
  "specs":"48 port GbE, 4 SFP+, managed","quantity":5,
  "notes":"Phải tương thích hạ tầng hiện có","source_page":45}]

## NỘI DUNG HSMT:
"""

COMMERCIAL_PROMPT = """Bạn là AI chuyên phân tích hồ sơ mời thầu (HSMT) Việt Nam.

## NHIỆM VỤ
Trích xuất ĐIỀU KIỆN THƯƠNG MẠI từ HSMT:
- Thời gian thực hiện hợp đồng
- Bảo hành (thời gian, phạm vi, điều kiện)
- Thanh toán (đợt, tỷ lệ %, điều kiện)
- Phạt chậm tiến độ (tỷ lệ/ngày)
- Bảo đảm thực hiện hợp đồng (giá trị, thời hạn)
- Tạm ứng (có/không, tỷ lệ)
- Bảo hiểm yêu cầu

## OUTPUT — JSON:
{"contract_duration":"12 tháng","warranty":{"period":"24 tháng","scope":"toàn bộ hệ thống"},
 "payment_terms":[{"milestone":"Nghiệm thu giai đoạn 1","percentage":30,"condition":"Hoàn thành lắp đặt"}],
 "late_penalty":"0.1%/ngày, tối đa 10%","performance_bond":{"value":"3% giá HĐ","duration":"đến hết bảo hành"},
 "advance_payment":{"allowed":true,"percentage":15,"condition":"Có bảo lãnh tạm ứng"},
 "insurance":"Bảo hiểm xây dựng","source_pages":[60,61,62]}

## NỘI DUNG HSMT:
"""

FULL_EXTRACT_PROMPT = """Bạn là AI chuyên phân tích hồ sơ mời thầu (HSMT) Việt Nam.

## NHIỆM VỤ
Đọc TOÀN BỘ văn bản HSMT và trích xuất 4 loại thông tin:

### 1. TIÊU CHÍ ĐÁNH GIÁ (criteria)
- Tính hợp lệ, năng lực, tài chính, kỹ thuật
- group: "Tư cách" | "Năng lực" | "Tài chính" | "Kỹ thuật"
- type: "bắt buộc" | "chấm điểm"
- Trích xuất tham số: min_count, min_value, time_window_years, certification, scope
- raw_text phải LẤY NGUYÊN VĂN ĐẦY ĐỦ CHI TIẾT từ HSMT, KHÔNG tóm tắt, KHÔNG rút gọn

### 2. HỒ SƠ CẦN NỘP (documents_required)
- Tất cả tài liệu nhà thầu phải chuẩn bị
- Đánh dấu bắt buộc/tùy chọn, mẫu biểu mẫu nếu có

### 3. YÊU CẦU KỸ THUẬT (technical_specs) — chỉ trích các hạng mục chính
- Thiết bị, giải pháp, nhân sự dự án

### 4. ĐIỀU KIỆN THƯƠNG MẠI (commercial_terms)
- Thời gian HĐ, bảo hành, thanh toán, phạt, bảo đảm

## OUTPUT — JSON (không markdown):
{
  "criteria": [{"id":"TC-001","raw_text":"...","group":"Năng lực","type":"bắt buộc",
    "parsed_params":{"min_count":null,"min_value":null,"time_window_years":null,
    "certification":null,"scope":"..."},"source_page":21}],
  "documents_required": [{"id":"HS-001","document_name":"...","is_mandatory":true,
    "template_ref":"Mẫu số 01","notes":"...","source_page":5}],
  "technical_specs": [{"id":"KT-001","category":"Thiết bị","item_name":"...",
    "specs":"...","quantity":1,"source_page":45}],
  "commercial_terms": {"contract_duration":"...","warranty":{"period":"...","scope":"..."},
    "payment_terms":[],"late_penalty":"...","performance_bond":{}}
}

Trích xuất ĐẦY ĐỦ, không bỏ sót tiêu chí nào.

## NỘI DUNG HSMT:
"""

CONTINUATION_PROMPT = """Tiếp tục trích xuất từ HSMT (phần tiếp theo).
Các ID đã trích xuất (KHÔNG lặp lại): {existing_ids}
Tiếp tục đánh số từ TC-{next_tc:03d}, HS-{next_hs:03d}, KT-{next_kt:03d}.
Trả cùng format JSON.

NỘI DUNG HSMT (tiếp):
"""


# ─── Main extract function ───────────────────────────────

def extract_requirements(
    markdown_path: str,
    toc_data: dict | None = None,
    output_dir: str | None = None,
) -> list[dict]:
    """
    Bóc tách toàn diện HSMT. Returns list[dict] (criteria) for backward compat.
    Full result saved to _extraction.json including documents, technical, commercial.
    """
    md_path = Path(markdown_path)
    full_text = md_path.read_text(encoding="utf-8")
    total_chars = len(full_text)

    logger.info(f"Requirement extraction: {total_chars:,} chars from {md_path.name}")

    # Always leverage extracted structure whenever cau_truc is present (even if PDF lacks explicit TOC page)
    has_toc = bool(toc_data and toc_data.get("cau_truc"))

    if has_toc:
        logger.info("[extract] TOC available — extracting by sections")
        result = _extract_by_sections(full_text, toc_data, md_path.name)
    else:
        logger.info("[extract] No TOC — full scan")
        result = _extract_full_scan(full_text)

    criteria = result.get("criteria", [])
    documents = result.get("documents_required", [])
    technical = result.get("technical_specs", [])
    commercial = result.get("commercial_terms", {})

    # Re-index criteria IDs
    for i, req in enumerate(criteria):
        req["id"] = f"TC-{i + 1:03d}"
    for i, doc in enumerate(documents):
        doc["id"] = f"HS-{i + 1:03d}"
    for i, spec in enumerate(technical):
        spec["id"] = f"KT-{i + 1:03d}"

    logger.info(f"Extracted: {len(criteria)} criteria, {len(documents)} documents, "
                f"{len(technical)} technical specs, commercial={'yes' if commercial else 'no'}")

    # Save full extraction result
    if output_dir:
        full_result = {
            "criteria": criteria,
            "documents_required": documents,
            "technical_specs": technical,
            "commercial_terms": commercial,
        }
        out_path = Path(output_dir) / (md_path.stem + "_extraction.json")
        out_path.write_text(json.dumps(full_result, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"Full extraction saved: {out_path}")

        # Also save requirements for backward compat
        req_path = Path(output_dir) / (md_path.stem + "_requirements.json")
        req_path.write_text(json.dumps(criteria, ensure_ascii=False, indent=2), encoding="utf-8")

    return criteria


def get_full_extraction(markdown_path: str, output_dir: str) -> dict:
    """Get full extraction result (criteria + documents + technical + commercial)."""
    md_path = Path(markdown_path)
    ext_path = Path(output_dir) / (md_path.stem + "_extraction.json")
    if ext_path.exists():
        return json.loads(ext_path.read_text(encoding="utf-8"))
    return {}


# ─── Strategy 1: Extract by TOC sections ─────────────────

def _extract_by_sections(full_text: str, toc_data: dict, filename: str) -> dict:
    """Use TOC to target specific sections for extraction."""
    sections = toc_data.get("cau_truc", [])

    criteria: list[dict] = []
    documents: list[dict] = []
    technical: list[dict] = []
    commercial: dict = {}

    # Map section names to extraction types
    section_mapping = _classify_sections(sections)

    for section_type, section_list in section_mapping.items():
        for section in section_list:
            start = section.get("trang_bat_dau", 1)
            end = section.get("trang_ket_thuc", start + 20)
            section_text = _extract_page_range(full_text, start, end)

            if not section_text or len(section_text) < 100:
                continue

            logger.info(f"[extract] Section '{section.get('ten', '')}' "
                        f"(p.{start}-{end}, {len(section_text):,} chars) → {section_type}")

            if section_type == "criteria":
                result = _call_extract(CRITERIA_PROMPT, section_text)
                if isinstance(result, list):
                    criteria.extend(result)

            elif section_type == "documents":
                result = _call_extract(DOCUMENTS_PROMPT, section_text)
                if isinstance(result, list):
                    documents.extend(result)

            elif section_type == "technical":
                result = _call_extract(TECHNICAL_PROMPT, section_text)
                if isinstance(result, list):
                    technical.extend(result)

            elif section_type == "commercial":
                result = _call_extract(COMMERCIAL_PROMPT, section_text)
                if isinstance(result, dict):
                    commercial = result

    # If no criteria found from sections, fallback to full scan
    if not criteria:
        logger.warning("[extract] No criteria from sections, falling back to full scan")
        fallback = _extract_full_scan(full_text)
        criteria = fallback.get("criteria", [])
        if not documents:
            documents = fallback.get("documents_required", [])

    return {
        "criteria": _deduplicate(criteria, "raw_text"),
        "documents_required": _deduplicate(documents, "document_name"),
        "technical_specs": technical,
        "commercial_terms": commercial,
    }


def _classify_sections(sections: list[dict]) -> dict[str, list[dict]]:
    """Map TOC sections to extraction types based on name patterns."""
    mapping: dict[str, list[dict]] = {
        "criteria": [],
        "documents": [],
        "technical": [],
        "commercial": [],
    }

    for s in sections:
        name = (s.get("ten") or "").lower()

        if any(w in name for w in ["tiêu chuẩn", "đánh giá", "tcdg", "chấm điểm", "năng lực", "tư cách"]):
            mapping["criteria"].append(s)
        elif any(w in name for w in ["biểu mẫu", "hồ sơ dự thầu", "bảng dữ liệu", "chỉ dẫn", "yêu cầu nộp"]):
            mapping["documents"].append(s)
        elif any(w in name for w in ["kỹ thuật", "yckt", "giải pháp", "thiết bị", "phạm vi"]):
            mapping["technical"].append(s)
        elif any(w in name for w in ["hợp đồng", "điều kiện", "thương mại", "thanh toán", "bảo hành"]):
            mapping["commercial"].append(s)
        elif any(w in name for w in ["chương iii", "chapter 3", "phần 3"]):
            mapping["criteria"].append(s)
        elif any(w in name for w in ["chương i", "chapter 1", "phần 1"]):
            mapping["documents"].append(s)
        elif any(w in name for w in ["chương v", "chapter 5", "phần 5"]):
            mapping["technical"].append(s)
        elif any(w in name for w in ["chương vi", "chapter 6", "phần 6"]):
            mapping["commercial"].append(s)

    for stype, slist in mapping.items():
        if slist:
            logger.info(f"[classify] {stype}: {[s.get('ten','')[:30] for s in slist]}")

    return mapping


# ─── Strategy 2: Full scan (no TOC) ──────────────────────

def _extract_full_scan(full_text: str) -> dict:
    """Scan full document — for HSMT without TOC."""
    total_chars = len(full_text)

    if total_chars <= MAX_CHARS_PER_CALL:
        logger.info(f"[full_scan] Single call: {total_chars:,} chars")
        return _extract_full_single(full_text)
    else:
        logger.info(f"[full_scan] Multi-call: {total_chars:,} chars, splitting by pages")
        return _extract_full_multi(full_text)


def _extract_full_single(text: str) -> dict:
    """Full document in 1 LLM call — extract all 4 types at once."""
    result = _call_extract(FULL_EXTRACT_PROMPT, text)

    if isinstance(result, dict):
        return {
            "criteria": result.get("criteria", []),
            "documents_required": result.get("documents_required", []),
            "technical_specs": result.get("technical_specs", []),
            "commercial_terms": result.get("commercial_terms", {}),
        }
    elif isinstance(result, list):
        # LLM returned just criteria array
        return {"criteria": result, "documents_required": [], "technical_specs": [], "commercial_terms": {}}
    return {"criteria": [], "documents_required": [], "technical_specs": [], "commercial_terms": {}}


def _extract_full_multi(text: str) -> dict:
    """Split by pages, extract each batch, merge."""
    batches = _split_by_pages(text)
    logger.info(f"[full_scan] Split into {len(batches)} batches")

    all_criteria: list[dict] = []
    all_documents: list[dict] = []
    all_technical: list[dict] = []
    commercial: dict = {}
    seen_texts: set[str] = set()

    for batch_idx, batch_text in enumerate(batches):
        logger.info(f"[full_scan] Batch {batch_idx + 1}/{len(batches)}: {len(batch_text):,} chars")

        if batch_idx == 0:
            result = _call_extract(FULL_EXTRACT_PROMPT, batch_text)
        else:
            existing = ", ".join(r.get("id", "") for r in (all_criteria[-5:] + all_documents[-3:]))
            prompt = CONTINUATION_PROMPT.format(
                existing_ids=existing,
                next_tc=len(all_criteria) + 1,
                next_hs=len(all_documents) + 1,
                next_kt=len(all_technical) + 1,
            )
            result = _call_extract(prompt, batch_text)

        if isinstance(result, dict):
            for c in result.get("criteria", []):
                raw = (c.get("raw_text") or "")[:100]
                if raw and raw not in seen_texts:
                    seen_texts.add(raw)
                    all_criteria.append(c)
            all_documents.extend(result.get("documents_required", []))
            all_technical.extend(result.get("technical_specs", []))
            if not commercial and result.get("commercial_terms"):
                commercial = result["commercial_terms"]
        elif isinstance(result, list):
            for c in result:
                raw = (c.get("raw_text") or "")[:100]
                if raw and raw not in seen_texts:
                    seen_texts.add(raw)
                    all_criteria.append(c)

    return {
        "criteria": all_criteria,
        "documents_required": _deduplicate(all_documents, "document_name"),
        "technical_specs": all_technical,
        "commercial_terms": commercial,
    }


# ─── Helpers ─────────────────────────────────────────────

def _call_extract(prompt: str, text: str) -> dict | list:
    """Call LLM for extraction with retry on failure."""
    full_prompt = prompt + text

    try:
        result = call_llm_json(
            step="extract_requirements",
            prompt=full_prompt,
            model="V Pro",
            temperature=0,
            max_tokens=32000,
        )
        return result
    except Exception as e:
        logger.warning(f"[extract] LLM call failed: {e}, retrying with compact text")
        # Retry: remove bbox annotations to reduce size
        compact = re.sub(r'<!-- bbox:\[.*?\] p:\d+ -->', '', text)
        compact = re.sub(r'\n{3,}', '\n\n', compact)
        try:
            return call_llm_json(
                step="extract_requirements",
                prompt=prompt + compact,
                model="V Pro",
                temperature=0,
                max_tokens=32000,
            )
        except Exception as e2:
            logger.error(f"[extract] Retry also failed: {e2}")
            return []


def _extract_page_range(full_text: str, start_page: int, end_page: int) -> str:
    """Extract text for a specific page range from markdown."""
    lines = full_text.split("\n")
    result_lines: list[str] = []
    current_page = 0
    in_range = False

    for line in lines:
        # Detect page markers
        if line.startswith("# Trang "):
            try:
                current_page = int(line.split("# Trang ")[1].strip())
            except ValueError:
                pass

        if current_page >= start_page:
            in_range = True
        if current_page > end_page:
            break

        if in_range:
            result_lines.append(line)

    return "\n".join(result_lines)


def _split_by_pages(text: str) -> list[str]:
    """Split full text into batches that fit MAX_CHARS_PER_CALL."""
    page_blocks = text.split("# Trang ")
    metadata = page_blocks[0]

    batches: list[str] = []
    current_batch = metadata

    for block in page_blocks[1:]:
        page_text = "# Trang " + block

        if len(current_batch) + len(page_text) > MAX_CHARS_PER_CALL and current_batch != metadata:
            batches.append(current_batch)
            current_batch = metadata

        current_batch += "\n" + page_text

    if current_batch != metadata:
        batches.append(current_batch)

    return batches


def _deduplicate(items: list[dict], key: str) -> list[dict]:
    """Deduplicate list of dicts by a key field."""
    seen: set[str] = set()
    result: list[dict] = []
    for item in items:
        val = (item.get(key) or "")[:80].lower()
        if val and val not in seen:
            seen.add(val)
            result.append(item)
    return result
