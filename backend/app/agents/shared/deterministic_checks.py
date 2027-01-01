"""
Deterministic evaluation helpers shared by Stage 2 (evidence_matching) and reevaluate:
  1. Financial ratio & threshold verification (DTBQ, Tài sản ròng, Nguồn lực tài chính)
  2. External attachment reference detection (MỤC 3.pdf, file đính kèm, ...)
  3. Transparent win-probability scoring model (no historical dataset → confidence='low')
"""
from __future__ import annotations

import re
from datetime import date

from app.core.normalize import conclusion_is_fail, conclusion_is_pass

_ATTACHMENT_RE = re.compile(
    r"(?:"
    r"file\s+đính\s+kèm|tệp\s+đính\s+kèm|tài\s+liệu\s+đính\s+kèm|"
    r"mục\s*3\s*\.pdf|phụ\s+lục\s+đính\s+kèm|đính\s+kèm\s+theo\s+e-?hsmt|"
    r"[\w\-]+\.(?:pdf|docx?|xlsx?)\b"
    r")",
    re.IGNORECASE,
)


def detect_external_attachment(req_text: str) -> dict | None:
    """Return attachment hint metadata if requirement delegates criteria to an external file."""
    if not req_text:
        return None
    m = _ATTACHMENT_RE.search(req_text)
    if not m:
        return None
    return {
        "needs_attachment_parse": True,
        "attachment_hint": m.group(0).strip(),
    }


def parse_required_years(req_text: str, default: int = 3) -> int:
    """Extract required number of fiscal years (e.g. '3 năm gần nhất') from text."""
    m = re.search(r"(\d{1,2})\s*năm\s*(?:tài\s*chính|gần\s*nhất|liên\s*tiếp|trở\s*lại)", req_text, re.IGNORECASE)
    if m:
        yrs = int(m.group(1))
        if 1 <= yrs <= 10:
            return yrs
    return default


def parse_vnd_amount(req_text: str) -> int | None:
    """Parse an explicit VND monetary threshold from Vietnamese E-HSMT text.

    Handles '2.524.000.000 đồng', '2,524 tỷ đồng', '500 triệu đồng', '500.000.000 VND'.
    Returns None if no clear monetary threshold is found.
    """
    if not req_text:
        return None

    # 1) tỷ / tỉ đồng (supports decimal comma or dot: '2,5 tỷ' or '2.5 tỷ')
    m_ty = re.search(r"(\d+(?:[.,]\d+)?)\s*t[ỷỉ]\s*(?:đồng|vnd)?", req_text, re.IGNORECASE)
    if m_ty:
        num = float(m_ty.group(1).replace(",", "."))
        return int(round(num * 1_000_000_000))

    # 2) triệu đồng
    m_tr = re.search(r"(\d+(?:[.,]\d+)?)\s*triệu\s*(?:đồng|vnd)?", req_text, re.IGNORECASE)
    if m_tr:
        num = float(m_tr.group(1).replace(",", "."))
        return int(round(num * 1_000_000))

    # 3) Full integer VND with thousand separators: 2.524.000.000 or 2,524,000,000
    m_full = re.search(
        r"(\d{1,3}(?:[.,]\d{3}){2,})\s*(?:đồng|vnđ|vnd)?",
        req_text,
        re.IGNORECASE,
    )
    if m_full:
        digits = re.sub(r"[.,]", "", m_full.group(1))
        val = int(digits)
        if val >= 1_000_000:
            return val

    # 4) Plain digits explicitly followed by VND / đồng
    m_plain = re.search(r"(\d{7,15})\s*(?:đồng|vnđ|vnd)\b", req_text, re.IGNORECASE)
    if m_plain:
        return int(m_plain.group(1))

    return None


def _fmt_vnd(amount: int | float) -> str:
    return f"{int(round(amount)):,}".replace(",", ".") + " VND"


def _yr(row: dict) -> int:
    return int(row.get("year") or row.get("fiscal_year") or 0)


def _net_worth(row: dict) -> int | None:
    val = row.get("equity") if row.get("equity") is not None else row.get("net_worth")
    return int(val) if val is not None else None


def _is_audited(row: dict) -> bool:
    return bool(row.get("audited") if row.get("audited") is not None else row.get("is_audited"))


def evaluate_financial_requirement(
    canonical_key: str,
    req_text: str,
    financials: list[dict],
    today: date | None = None,
) -> dict | None:
    """Deterministically evaluate DTBQ / TAI_SAN_RONG / NGUON_LUC_TAI_CHINH from DB financials.

    Returns a matching result dict fragment {'conclusion', 'evidence_used', 'reasoning', 'gap'}
    when deterministic evaluation applies, or None to fall back to LLM.
    """
    if canonical_key not in ("BCTC_DTBQ", "BCTC_TSR", "NGUON_LUC_TC"):
        return None

    today = today or date.today()
    max_closed_year = today.year - 1
    valid_rows = sorted(
        [f for f in (financials or []) if isinstance(f, dict) and 0 < _yr(f) <= max_closed_year],
        key=_yr,
        reverse=True,
    )

    if not valid_rows:
        return {
            "conclusion": "Chưa đủ căn cứ",
            "evidence_used": [],
            "reasoning": f"Chưa có dữ liệu BCTC các năm <= {max_closed_year} trong hồ sơ năng lực.",
            "gap": f"Cần bổ sung BCTC đã kiểm toán/xác nhận thuế (tối đa đến năm {max_closed_year}).",
        }

    if canonical_key == "BCTC_DTBQ":
        req_vnd = parse_vnd_amount(req_text)
        if req_vnd is None:
            return None
        n_years = parse_required_years(req_text, default=3)
        with_rev = [r for r in valid_rows if r.get("revenue") is not None]
        if len(with_rev) < n_years:
            years_have = [str(_yr(r)) for r in with_rev]
            return {
                "conclusion": "Chưa đủ căn cứ",
                "evidence_used": [f"BCTC {y}" for y in years_have],
                "reasoning": (
                    f"Hồ sơ mới có doanh thu {len(with_rev)}/{n_years} năm ({', '.join(years_have) or 'trống'}), "
                    f"chưa đủ {n_years} năm để tính doanh thu bình quân so với ngưỡng {_fmt_vnd(req_vnd)}."
                ),
                "gap": f"Cần bổ sung đủ {n_years} năm BCTC gần nhất (đến năm {max_closed_year}).",
            }
        picked = with_rev[:n_years]
        revs = [int(r["revenue"]) for r in picked]
        avg_rev = sum(revs) / n_years
        years_str = ", ".join(str(_yr(r)) for r in picked)
        ev_names = [f"BCTC {_yr(r)}" for r in picked]
        detail_parts = ", ".join(f"{_yr(r)}: {_fmt_vnd(r['revenue'])}" for r in picked)
        if avg_rev >= req_vnd:
            return {
                "conclusion": "Đạt",
                "evidence_used": ev_names,
                "reasoning": (
                    f"Tính toán trực tiếp từ BCTC {n_years} năm ({years_str}: {detail_parts}): "
                    f"doanh thu bình quân = {_fmt_vnd(avg_rev)} >= yêu cầu {_fmt_vnd(req_vnd)}."
                ),
                "gap": None,
            }
        return {
            "conclusion": "Không đạt",
            "evidence_used": ev_names,
            "reasoning": (
                f"Tính toán trực tiếp từ BCTC {n_years} năm ({years_str}: {detail_parts}): "
                f"doanh thu bình quân = {_fmt_vnd(avg_rev)} < yêu cầu {_fmt_vnd(req_vnd)}."
            ),
            "gap": f"Doanh thu bình quân thiếu {_fmt_vnd(req_vnd - avg_rev)} so với yêu cầu E-HSMT.",
        }

    if canonical_key == "BCTC_TSR":
        audited = [r for r in valid_rows if _is_audited(r) and _net_worth(r) is not None]
        pool = audited or [r for r in valid_rows if _net_worth(r) is not None]
        if not pool:
            return {
                "conclusion": "Chưa đủ căn cứ",
                "evidence_used": [],
                "reasoning": "Các bản BCTC hiện có chưa điền giá trị tài sản ròng / vốn chủ sở hữu.",
                "gap": "Cần cập nhật chỉ tiêu Giá trị tài sản ròng (equity) từ BCTC năm gần nhất.",
            }
        latest = pool[0]
        nw = _net_worth(latest) or 0
        req_vnd = parse_vnd_amount(req_text)
        threshold = req_vnd if req_vnd is not None else 1  # default: > 0 ("dương")
        ev_name = f"BCTC {_yr(latest)}" + (" (kiểm toán)" if _is_audited(latest) else "")
        ok = nw >= threshold if req_vnd is not None else nw > 0
        cond_label = f">= {_fmt_vnd(threshold)}" if req_vnd is not None else "> 0"
        if ok:
            return {
                "conclusion": "Đạt",
                "evidence_used": [ev_name],
                "reasoning": f"Giá trị tài sản ròng (vốn CSH) năm {_yr(latest)} = {_fmt_vnd(nw)} ({cond_label}).",
                "gap": None,
            }
        return {
            "conclusion": "Không đạt",
            "evidence_used": [ev_name],
            "reasoning": f"Giá trị tài sản ròng (vốn CSH) năm {_yr(latest)} = {_fmt_vnd(nw)}, không đạt ngưỡng {cond_label}.",
            "gap": "Giá trị tài sản ròng không đáp ứng yêu cầu tối thiểu của E-HSMT.",
        }

    if canonical_key == "NGUON_LUC_TC":
        req_vnd = parse_vnd_amount(req_text)
        if req_vnd is None:
            return None
        latest = valid_rows[0]
        wc = latest.get("working_capital")
        if wc is None and latest.get("current_assets") is not None and latest.get("short_term_debt") is not None:
            wc = int(latest["current_assets"]) - int(latest["short_term_debt"])
        credit = int(latest.get("credit_line") or 0)
        if wc is None:
            # DB table financials doesn't store working_capital separately; pass deterministically if credit_line alone covers it
            if credit >= req_vnd:
                return {
                    "conclusion": "Đạt",
                    "evidence_used": [f"BCTC {_yr(latest)} + Hạn mức tín dụng"],
                    "reasoning": (
                        f"Hạn mức tín dụng hiện có ({_fmt_vnd(credit)}) >= yêu cầu nguồn lực tài chính ({_fmt_vnd(req_vnd)})."
                    ),
                    "gap": None,
                }
            return None
        wc_val = int(wc or 0)
        nltc = wc_val + credit
        ev_name = f"BCTC {_yr(latest)}" + (" + Hạn mức tín dụng" if credit > 0 else "")
        if nltc >= req_vnd:
            return {
                "conclusion": "Đạt",
                "evidence_used": [ev_name],
                "reasoning": (
                    f"Nguồn lực tài chính năm {_yr(latest)} = vốn lưu động ({_fmt_vnd(wc_val)}) "
                    f"+ hạn mức tín dụng ({_fmt_vnd(credit)}) = {_fmt_vnd(nltc)} >= yêu cầu {_fmt_vnd(req_vnd)}."
                ),
                "gap": None,
            }
        return {
            "conclusion": "Không đạt",
            "evidence_used": [ev_name],
            "reasoning": (
                f"Nguồn lực tài chính năm {_yr(latest)} = vốn lưu động ({_fmt_vnd(wc_val)}) "
                f"+ hạn mức tín dụng ({_fmt_vnd(credit)}) = {_fmt_vnd(nltc)} < yêu cầu {_fmt_vnd(req_vnd)}."
            ),
            "gap": f"Nguồn lực tài chính thiếu {_fmt_vnd(req_vnd - nltc)} (có thể bổ sung cam kết tín dụng ngân hàng).",
        }

    return None


def compute_win_probability(matching_results: list[dict], tender_title: str = "") -> dict:
    """Deterministic scoring model for win probability when no historical bid dataset exists."""
    evaluable = [
        m for m in matching_results
        if not str(m.get("canonical_key") or "").startswith("PHUONG_PHAP_CHAM_GIA")
        and m.get("gap") is not None or conclusion_is_pass(m.get("conclusion")) or conclusion_is_fail(m.get("conclusion"))
    ]
    # Separate capability criteria vs pure legal declarations
    decl_keys = {
        "BAO_DAM_CANH_TRANH", "KHONG_CAM_THAU", "KHONG_HINH_SU", "KHONG_TAM_NGUNG",
        "PHAP_LY_CHUNG", "THOA_THUAN_LIEN_DANH",
    }
    cap_items = [m for m in evaluable if m.get("canonical_key") not in decl_keys]
    decl_items = [m for m in evaluable if m.get("canonical_key") in decl_keys]

    passed_cap = sum(1 for m in cap_items if conclusion_is_pass(m.get("conclusion")))
    failed_cap = sum(1 for m in cap_items if conclusion_is_fail(m.get("conclusion")))
    failed_all = sum(1 for m in matching_results if conclusion_is_fail(m.get("conclusion")))
    total_cap = len(cap_items)

    if failed_all > 0:
        win_prob = 0.05
    elif total_cap == 0:
        win_prob = 0.25
    else:
        ratio = passed_cap / total_cap
        win_prob = round(0.15 + 0.70 * ratio, 2)

    strengths = [
        f"{m.get('requirement_id')}: Đạt ({m.get('canonical_key') or 'tiêu chí'})"
        for m in cap_items if conclusion_is_pass(m.get("conclusion"))
    ][:5]
    weaknesses = [
        f"{m.get('requirement_id')}: {m.get('conclusion')} — {(m.get('gap') or m.get('reasoning') or '')[:90]}"
        for m in cap_items if not conclusion_is_pass(m.get("conclusion"))
    ][:5]

    reasoning = (
        f"Ước lượng theo mô hình điểm năng lực (chưa có dữ liệu lịch sử đấu thầu): "
        f"Đạt {passed_cap}/{total_cap} tiêu chí năng lực đối chiếu trực tiếp, "
        f"Không đạt {failed_all} tiêu chí, và {len(decl_items)} cam kết/tư cách pháp lý cần rà soát khi nộp thầu."
    )

    return {
        "win_probability": win_prob,
        "confidence_level": "low",
        "basis": "scoring_model_no_history",
        "strengths": strengths,
        "weaknesses": weaknesses,
        "reasoning": reasoning,
    }
