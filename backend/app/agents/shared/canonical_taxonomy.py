"""
Canonical Taxonomy & Hybrid Scoring for Vietnamese E-HSMT Evidence Matching.

Version: v2.1-audit-fix (2027-01-01)
Key fixes over v1.0:
1. Accent-aware word-boundary matching (`(?<!\\w)...(?!\\w)`) so stripped-accent
   substrings cannot collide ("có phân" != "cổ phần", "chuyển giao" != "chuyên gia").
2. Prefix/heading-first classification (`req_text[:200]`) before full-text scan so
   boilerplate tail clauses ("Nhà thầu liên danh: ...", "vi phạm quy định") cannot
   override the true criterion category.
3. Added `KHONG_TAM_NGUNG` (`declaration_only=True`), `NANG_LUC_SAN_XUAT`,
   `PHUONG_PHAP_CHAM_GIA` (`evaluation_only=True`), and `GIAI_PHAP_KY_THUAT`.
4. Ordered `NHAN_SU_CHU_CHOT`, `THIET_BI`, `BAO_HANH_HOP_DONG`, `NANG_LUC_SAN_XUAT`,
   `UY_TIN_THAU` strictly ahead of `HD_TUONG_TU` and `DOI_TAC_THAU_PHU`.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class CanonicalRule:
    key: str
    patterns: tuple[str, ...]
    allowed_types: tuple[str, ...]  # empty tuple = declaration / eval-only / general
    keywords: tuple[str, ...]
    declaration_only: bool = False
    evaluation_only: bool = False
    accent_sensitive: bool = True  # Avoid stripping accents to prevent Vietnamese collisions


# Order matters: more specific rules strictly first!
RULES: tuple[CanonicalRule, ...] = (
    # --- Pure evaluation / scoring rules (NOT HSNL capability criteria) ---
    CanonicalRule(
        key="PHUONG_PHAP_CHAM_GIA",
        patterns=(
            "phương pháp giá thấp nhất",
            "phương pháp đánh giá về giá",
            "tiêu chuẩn đánh giá về tài chính",
            "xếp hạng nhà thầu",
            "giá đánh giá",
        ),
        allowed_types=(),
        keywords=("giá dự thầu", "giảm giá", "ưu đãi"),
        evaluation_only=True,
    ),
    # --- Pure legal declarations (no matching record exists in capability DB tables) ---
    CanonicalRule(
        key="KHONG_TAM_NGUNG",
        patterns=("tạm ngừng, chấm dứt tham gia hệ thống", "tạm ngừng tham gia hệ thống", "chấm dứt tham gia hệ thống"),
        allowed_types=(),
        keywords=("tạm ngừng", "hệ thống"),
        declaration_only=True,
    ),
    CanonicalRule(
        key="KHONG_CAM_THAU",
        patterns=(
            "bị cấm tham dự thầu",
            "cấm tham gia đấu thầu",
            "bị tòa án kết án",
            "truy cứu trách nhiệm hình sự",
        ),
        allowed_types=(),
        keywords=("cấm tham dự thầu", "cam kết", "kết án"),
        declaration_only=True,
    ),
    CanonicalRule(
        key="BAO_DAM_CANH_TRANH",
        patterns=("bảo đảm cạnh tranh", "cổ phần", "vốn góp trên 30%", "vốn góp trên 20%", "độc lập về pháp lý"),
        allowed_types=(),
        keywords=("bảo đảm cạnh tranh", "độc lập", "cổ phần", "vốn góp"),
        declaration_only=True,
    ),
    CanonicalRule(
        key="KHONG_HINH_SU",
        patterns=("đang trong quá trình giải thể", "phá sản", "thu hồi giấy chứng nhận"),
        allowed_types=(),
        keywords=("hình sự", "phá sản", "giải thể"),
        declaration_only=True,
    ),
    # --- Specific bid/commercial requirements (must precede generic HD_TUONG_TU / DOI_TAC_THAU_PHU) ---
    CanonicalRule(
        key="BAO_DAM_DU_THAU",
        patterns=("bảo đảm dự thầu", "bđdt", "thư bảo lãnh dự thầu", "giấy chứng nhận bảo hiểm bảo lãnh"),
        allowed_types=("financial", "company"),
        keywords=("bảo đảm dự thầu", "bảo lãnh", "vốn"),
    ),
    CanonicalRule(
        key="THOA_THUAN_LIEN_DANH",
        patterns=("thỏa thuận liên danh", "phân chia công việc trong liên danh"),
        allowed_types=("partner", "certification"),
        keywords=("liên danh", "thỏa thuận", "mẫu số 03"),
    ),
    CanonicalRule(
        key="THUE_NGHIA_VU",
        patterns=("kê khai thuế", "nộp thuế", "nghĩa vụ thuế", "cơ quan thuế"),
        allowed_types=("company", "financial", "certification"),
        keywords=("thuế", "kê khai", "nộp thuế", "năm tài chính"),
    ),
    CanonicalRule(
        key="NANG_LUC_SAN_XUAT",
        patterns=("năng lực sản xuất hàng hóa", "năng lực sản xuất", "công suất thiết kế", "sản lượng sản xuất"),
        allowed_types=("company", "certification", "partner"),
        keywords=("sản xuất", "công suất", "sản lượng", "nhà máy"),
    ),
    CanonicalRule(
        key="BAO_HANH_HOP_DONG",
        patterns=(
            "khả năng bảo hành",
            "dịch vụ sau bán hàng",
            "cung cấp phụ tùng thay thế",
            "bảo đảm thực hiện hợp đồng",
            "nghĩa vụ bảo hành",
        ),
        allowed_types=("certification", "partner", "company", "contract"),
        keywords=("bảo hành", "bảo trì", "phụ tùng", "cam kết"),
    ),
    # --- Reputation (before HD_TUONG_TU and generic keywords) ---
    CanonicalRule(
        key="UY_TIN_THAU",
        patterns=(
            "uy tín của nhà thầu",
            "không hoàn thành hợp đồng",
            "lịch sử không hoàn thành",
            "không hoàn thành do lỗi",
            "chấm dứt hợp đồng",
            "hợp đồng không hoàn thành",
        ),
        allowed_types=("contract",),
        keywords=("hợp đồng", "hoàn thành", "trạng thái", "lỗi"),
    ),
    # --- Personnel & Equipment (MUST precede HD_TUONG_TU because personnel criteria often mention "loại kết cấu"/"công trình") ---
    CanonicalRule(
        key="NHAN_SU_CHU_CHOT",
        patterns=(
            "nhân sự chủ chốt",
            "chỉ huy trưởng",
            "chủ nhiệm thẩm tra",
            "chủ trì thẩm tra",
            "cán bộ kỹ thuật",
            "cán bộ kĩ thuật",
            "chứng chỉ hành nghề",
            "cchđxd",
            "kỹ sư",
            "chuyên gia",
        ),
        allowed_types=("personnel",),
        keywords=("nhân sự", "chỉ huy", "kỹ sư", "chuyên gia", "chứng chỉ", "kinh nghiệm", "năm"),
    ),
    CanonicalRule(
        key="THIET_BI",
        patterns=("thiết bị thi công", "thiết bị chủ yếu", "máy đào", "dung tích gầu", "cần cẩu", "máy ủi", "xe lu", "máy trộn"),
        allowed_types=("equipment",),
        keywords=("thiết bị", "máy", "số lượng", "công suất", "dung tích", "sở hữu", "thuê"),
    ),
    # --- Financials ---
    CanonicalRule(
        key="BCTC_TSR",
        patterns=("tài sản ròng", "vốn chủ sở hữu", "giá trị tài sản ròng"),
        allowed_types=("financial",),
        keywords=("tài sản ròng", "vốn chủ sở hữu", "bctc", "kiểm toán"),
    ),
    CanonicalRule(
        key="BCTC_DTBQ",
        patterns=("doanh thu bình quân", "doanh thu hằng năm", "doanh thu tối thiểu", "dtbq"),
        allowed_types=("financial",),
        keywords=("doanh thu", "bctc", "kiểm toán", "năm"),
    ),
    CanonicalRule(
        key="NGUON_LUC_TC",
        patterns=("nguồn lực tài chính", "nltc", "cam kết cung cấp tín dụng", "hạn mức tín dụng", "thanh khoản cao"),
        allowed_types=("financial",),
        keywords=("tài chính", "vốn", "tín dụng", "bctc"),
    ),
    # --- Legal & Company size ---
    CanonicalRule(
        key="GPKD_CAP_DN",
        patterns=(
            "cấp doanh nghiệp",
            "doanh nghiệp nhỏ",
            "siêu nhỏ",
            "đăng ký doanh nghiệp",
            "tư cách hợp lệ",
            "điều kiện năng lực hoạt động",
        ),
        allowed_types=("company", "certification"),
        keywords=("doanh nghiệp", "mst", "vốn điều lệ", "đăng ký", "siêu nhỏ", "nhỏ", "năng lực hoạt động"),
    ),
    # --- Technical / Methodology (before HD_TUONG_TU so methodology mentioning "hợp đồng" stays technical) ---
    CanonicalRule(
        key="GIAI_PHAP_KY_THUAT",
        patterns=(
            "giải pháp và phương pháp luận",
            "tiêu chuẩn đánh giá về kỹ thuật",
            "tổng cộng điểm kỹ thuật",
            "biện pháp tổ chức thi công",
        ),
        allowed_types=(),
        keywords=("giải pháp", "phương pháp luận", "kỹ thuật"),
    ),
    # --- Experience / Contracts ---
    CanonicalRule(
        key="HD_TUONG_TU",
        patterns=(
            "hợp đồng tương tự",
            "hđtt",
            "kinh nghiệm thực hiện hợp đồng",
            "kinh nghiệm cụ thể trong thực hiện",
            "kinh nghiệm và năng lực của nhà thầu",
            "tối thiểu 01 hợp đồng",
            "tối thiểu 01 công trình",
            "hoàn thành toàn bộ",
            "hoàn thành phần lớn",
            "nhà thầu đã hoàn thành",
        ),
        allowed_types=("contract",),
        keywords=("hợp đồng", "nghiệm thu", "giá trị", "tương tự", "thi công", "cung cấp", "công trình"),
    ),
    # --- Certifications / Licenses / MAF / Standards ---
    CanonicalRule(
        key="CHUNG_CHI_ISO",
        patterns=("iso", "chứng chỉ", "giấy phép", "ủy quyền bán hàng", "maf", "co/cq", "an toàn thông tin", "tiêu chuẩn chất lượng"),
        allowed_types=("certification", "partner", "contract"),
        keywords=("iso", "chứng chỉ", "giấy phép", "ủy quyền", "tiêu chuẩn", "bảo mật", "hết hạn"),
    ),
    # --- Partners / Subcontractors ---
    CanonicalRule(
        key="DOI_TAC_THAU_PHU",
        patterns=("nhà thầu phụ", "đối tác", "hãng sản xuất", "công ty con"),
        allowed_types=("partner", "certification"),
        keywords=("đối tác", "hãng", "thầu phụ", "ủy quyền"),
    ),
    CanonicalRule(
        key="HACH_TOAN_DOC_LAP",
        patterns=("hạch toán tài chính độc lập",),
        allowed_types=("financial", "company"),
        keywords=("bctc", "kiểm toán", "doanh nghiệp", "tài chính"),
    ),
)

# Synonym groups used to expand keyword overlap checks.
SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    ("doanh thu binh quan", "dtbq", "doanh thu hang nam", "doanh thu"),
    ("nguon luc tai chinh", "nltc", "cam ket tin dung", "von luu dong"),
    ("hop dong tuong tu", "hdtt", "hop dong", "nghiem thu", "cong trinh tuong tu"),
    ("khong hoan thanh", "uy tin", "cham dut hop dong", "do loi cua nha thau"),
    ("ke khai thue", "nop thue", "nghia vu thue", "thue"),
    ("nhan su chu chot", "chi huy truong", "ky su", "chuyen gia"),
    ("chung chi hanh nghe", "cchdxd", "chung chi", "giay phep"),
    ("mang khong day", "wifi", "wi-fi", "wireless", "access point"),
    ("thiet bi mang", "switch", "router", "firewall", "lan", "nac"),
    ("an toan thong tin", "attt", "bao mat", "iso 27001", "iso/iec 27001"),
    ("bao cao tai chinh", "bctc", "kiem toan", "tai san rong", "von chu so huu"),
    ("thiet bi thi cong", "thiet bi chu yeu", "may dao", "may ui", "can cau"),
    ("dien toan dam may", "cloud", "aws", "azure", "gcp", "iaas", "paas"),
)


def normalize_vi(text: str) -> str:
    """Lowercase, strip Vietnamese accents, collapse whitespace for lexical overlap scoring."""
    if not text:
        return ""
    s = text.lower().replace("đ", "d")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9/.,+-]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _matches_phrase(haystack_low: str, phrase: str) -> bool:
    """Accent-sensitive word-boundary match so 'có phân' != 'cổ phần' and 'chuyển giao' != 'chuyên gia'."""
    p = phrase.lower().strip()
    if not p:
        return False
    pattern = r"(?<!\w)" + re.escape(p) + r"(?!\w)"
    return re.search(pattern, haystack_low) is not None


def _pack(rule: CanonicalRule) -> dict:
    return {
        "canonical_key": rule.key,
        "allowed_types": list(rule.allowed_types),
        "keywords": list(rule.keywords),
        "declaration_only": rule.declaration_only,
        "evaluation_only": rule.evaluation_only,
    }


def classify_requirement(req_text: str, group: str | None = None) -> dict:
    """
    Classify a requirement into a canonical_key and allowed Qdrant evidence_types.

    Strategy:
    1. Match against the criterion HEADING/PREFIX (first 200 chars) first so boilerplate
       tail clauses ("Nhà thầu liên danh: ...", "loại kết cấu ...") do not hijack the category.
    2. If no prefix match, scan the full text using accent-sensitive word boundaries.
    3. Fallback to group label if text is terse.
    """
    low_req = (req_text or "").lower().strip()
    low_head = low_req[:200]
    low_grp = (group or "").lower()
    norm_combined = normalize_vi(f"{low_req} {low_grp}")

    # Pass 1: Heading / prefix (high precision)
    for rule in RULES:
        if any(_matches_phrase(low_head, p) for p in rule.patterns):
            return _pack(rule)

    # Pass 2: Full text with strict accent-sensitive word boundaries
    for rule in RULES:
        if any(_matches_phrase(low_req, p) for p in rule.patterns):
            return _pack(rule)

    # Pass 3: Group-level fallback when text is terse
    if "tài chính" in low_grp or "tai chinh" in norm_combined:
        return {"canonical_key": "TAI_CHINH_CHUNG", "allowed_types": ["financial"], "keywords": ["doanh thu", "bctc", "vốn"], "declaration_only": False, "evaluation_only": False}
    if "nhân sự" in low_grp or "nhan su" in norm_combined:
        return {"canonical_key": "NHAN_SU_CHU_CHOT", "allowed_types": ["personnel"], "keywords": ["nhân sự", "chứng chỉ", "kinh nghiệm"], "declaration_only": False, "evaluation_only": False}
    if "thiết bị" in low_grp or "thiet bi" in norm_combined:
        return {"canonical_key": "THIET_BI", "allowed_types": ["equipment"], "keywords": ["thiết bị", "máy", "số lượng"], "declaration_only": False, "evaluation_only": False}
    if "kinh nghiệm" in low_grp or "kinh nghiem" in norm_combined:
        return {"canonical_key": "HD_TUONG_TU", "allowed_types": ["contract"], "keywords": ["hợp đồng", "nghiệm thu", "giá trị"], "declaration_only": False, "evaluation_only": False}
    if "tư cách" in low_grp or "pháp lý" in low_grp:
        return {"canonical_key": "PHAP_LY_CHUNG", "allowed_types": ["company", "certification"], "keywords": ["doanh nghiệp", "giấy phép", "đăng ký"], "declaration_only": False, "evaluation_only": False}

    return {"canonical_key": "KY_THUAT_CHUNG", "allowed_types": [], "keywords": [], "declaration_only": False, "evaluation_only": False}


def compute_keyword_score(req_text: str, evidence_text: str, seed_keywords: list[str] | None = None) -> float:
    """Compute hybrid lexical + synonym overlap score in [0.0, 1.0] between requirement and evidence."""
    norm_req = normalize_vi(req_text)
    norm_ev = normalize_vi(evidence_text)
    if not norm_req or not norm_ev:
        return 0.0

    hits = 0.0
    total = 0.0

    for kw in (seed_keywords or []):
        nkw = normalize_vi(kw)
        if not nkw:
            continue
        total += 1.0
        if nkw in norm_ev:
            hits += 1.0

    for grp in SYNONYM_GROUPS:
        if any(alias in norm_req for alias in grp):
            total += 1.5
            if any(alias in norm_ev for alias in grp):
                hits += 1.5

    codes = set(re.findall(r"\b(?:iso(?:/iec)?\s*\d+|pmp|ccna|ccnp|ccie|itil|aws|azure|gcp|cchdxd|bctc|nltc|hdtt)\b", norm_req))
    for code in codes:
        total += 1.5
        if code in norm_ev:
            hits += 1.5

    if total == 0.0:
        return 0.0
    return round(min(1.0, hits / total), 4)


def compute_final_score(semantic_score: float, keyword_score: float) -> float:
    """Weighted hybrid score: 70% semantic + 30% keyword/synonym."""
    return round(min(1.0, max(0.0, 0.70 * semantic_score + 0.30 * keyword_score)), 4)
