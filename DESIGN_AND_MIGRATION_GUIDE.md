# Tài liệu Thiết kế, Tối ưu & Chuyển giao Hệ thống BidFusion AI (`v2.3-det-fixes`)

> **Đối tượng đọc:** Nhóm phát triển / Owner của repo gốc `C:\Users\phong tran\Documents\GitHub\BidFusion-AI` (commit tham chiếu: `1afdd92`).
> **Phiên bản tài liệu hóa:** `E:\BidFusion-AI` (`v2.3-det-fixes`, cập nhật `2027-01-02`).
> **Mục tiêu:** Giải thích chi tiết kiến trúc mới, toàn bộ các tối ưu hiệu năng/chi phí, hồ sơ các lỗi thực tế đã phát hiện khi chạy trên E-HSMT thật, hướng dẫn port code sang repo gốc, và đóng gói sẵn **bộ dữ liệu Hồ sơ năng lực (HSNL) 5 lĩnh vực + kịch bản kiểm thử** mà bản gốc chưa có.

---

## 1. Bối cảnh & Tổng quan Kiến trúc sau nâng cấp

So với bản gốc (`1afdd92` / `7340d50`), bản `E:\BidFusion-AI` tập trung giải quyết 4 bài toán cốt lõi khi đưa hệ thống vào chạy thật trên E-HSMT Việt Nam (90–165 trang/gói):

1. **Độ ổn định & Chi phí LLM:** Tránh sập pipeline khi gặp `503 UNAVAILABLE`, `429 RATE_LIMIT`, `404` model cũ, hoặc JSON bị cắt cụt do thinking tokens.
2. **Tái sử dụng dữ liệu (Stage 1 Cache + Normalized DB):** Bóc tách 1 lần theo SHA-256 `file_hash`, tái sử dụng xuyên công ty/tài khoản, giảm thời gian đối chiếu lại từ **12–23 phút xuống ~45–60 giây**.
3. **Độ chính xác tầng Đối chiếu (Stage 2):** Kết hợp **Vector Search + Taxonomy tiếng Việt có dấu + Kiểm toán số học Python (Deterministic)** để loại bỏ lỗi nhầm từ khóa, sai ngày hiện tại, chứng chỉ hết hạn và tính nhầm doanh thu bình quân.
4. **Đa công ty (Multi-tenant) & Bộ dữ liệu kiểm thử chuẩn:** Khóa lỗ hổng IDOR và bổ sung 5 công ty giả định đa dạng bao phủ đủ 5 lĩnh vực tầng 1 (*Xây lắp, Hàng hóa, Phi tư vấn, Tư vấn, Hỗn hợp*) kèm Ground Truth.

```text
PDF E-HSMT ──▶ SHA-256 file_hash
                  │
                  ├─[Cache HIT]──────────────────────────────────────────────────────┐
                  │                                                                  ▼
                  └─[Cache MISS]─▶ Stage 1 (Understand)                       Stage 2 (Verify)
                                     ├─ pdf→md + TOC (16K tokens)               ├─ index_capabilities (check hạn động)
                                     ├─ extract_requirements (has_toc fix)      ├─ classify_requirement (VN taxonomy \b)
                                     └─ _slice_cover_and_chapter2 (E-BDL)       ├─ Deterministic Python (DTBQ/TSR/NLTC)
                                                                                ├─ Hybrid Qdrant (top_k=8 cho NS/HĐ/TB)
                                                                                └─ compute_win_probability (scoring model)
                                                                                           │
                                                                                           ▼
                                                                             Postgres (tenders + extracted_requirements + evidence_matches)
```

---

## 2. Chi tiết 10 Nhóm Thay đổi & Tối ưu Kỹ thuật

### 2.1. Hạ tầng LLM & Chống sập Pipeline (`llm_client.py`, `config.py`, `cost_tracker.py`)
- **Multi-key pool & tách rõ loại lỗi (`backend/app/config.py`, `backend/app/agents/shared/llm_client.py`):**
  - Hỗ trợ pool nhiều API key qua `GEMINI_API_KEYS` (cấu hình thực tế 4 key hoạt động).
  - **Lỗi thuộc về Key (`429 / quota / 401 / 403`):** Mới đánh dấu cooldown key đó `60s` và xoay sang key kế tiếp.
  - **Lỗi quá tải server (`503 / 500 / 504`):** **Tuyệt đối không cooldown key** (tránh khóa nhầm toàn bộ key sạch khi model Google quá tải). Thực hiện exponential backoff `2s → 4s` (+ jitter) tối đa 2 lần; nếu vẫn `503` thì cooldown **ở cấp độ model** `120s` (`mark_gemini_model_cooldown`) và fallback tự động sang các model `3.x` đã kiểm chứng (`gemini-3.5-flash → gemini-3.6-flash → gemini-3.5-flash-lite → gemini-3.1-flash-lite`). Loại bỏ các model `2.5-*` trả `404` trên tài khoản mới (`gemini-2.5-pro` map sang `gemini-3.8-flash`).
- **Chống cắt cụt JSON:** Bật native JSON mode (`response_mime_type="application/json"`), hàm `_parse_json_with_repair()`, và tự retry 1 lần nâng `max_tokens >= 16000` khi dính `JSONDecodeError` do thinking tokens.
- **SmartBot fallback:** Khử trùng tiền tố `Bearer ` trong header; `call_llm()` tự fallback `SmartBot → Gemini` nếu SmartBot lỗi hoặc trả rỗng; `monitoring.py` tự fallback về `"gemini"` nếu máy dev chưa cấu hình SmartBot.

### 2.2. Chuyển đổi Embedding Azure → Gemini (`rag_indexer.py`)
- Thay Azure `text-embedding-3-large` bằng `google-genai` `client.models.embed_content` dùng `gemini-embedding-001` giữ nguyên chiều `3072` tương thích Qdrant.
- Chia batch `<= 100` văn bản và dùng chung bộ xoay key / backoff `503` từ `llm_client.py`.
- Cập nhật bảng giá trong `cost_tracker.py` cho `gemini-embedding-001`, `gemini-3.1-flash-lite`, `gemini-3.6-flash`, `gemini-3.7-flash`.

### 2.3. Tối ưu Bóc tách Mục lục, Tiêu chí & Đọc Chương II (`toc_extractor.py`, `requirement_extractor.py`, `pipeline/graph.py`, `schemas/tender.py`)
- **Mục lục (`toc_extractor.py`):** Nâng `max_tokens` từ `4000 → 16000`; rút gọn `_build_heading_scan()` (bỏ dòng bảng `|`, cắt heading `<= 160` ký tự) để giảm prompt từ `~144K` ký tự xuống mức gọn nhẹ.
- **Không bỏ rơi TOC (`requirement_extractor.py`):** Sửa điều kiện `has_toc = bool(toc_data and toc_data.get("cau_truc"))` để tận dụng cấu trúc chương đã bóc ngay cả khi PDF không có trang "Mục lục" riêng (`co_muc_luc=false`).
- **Đọc đúng Trang bìa + Chương II / E-BDL (`pipeline/graph.py`):**
  - **Vấn đề ở bản gốc:** Chỉ đọc `md_text[:15000]` (chỉ tới đầu Chương I) và thiếu `encoding="utf-8"` khi đọc file trên Windows → mất sạch `procuring_entity`, `bid_security_amount`, `evaluation_method`, `validity_period_days`, `funding_source`.
  - **Giải pháp (`_slice_cover_and_chapter2`):** Luôn lấy `# Trang 1–2` (Trang bìa), sau đó lấy đúng khoảng trang Chương II / Bảng dữ liệu đấu thầu từ `toc["cau_truc"]` (hoặc fallback quét trực tiếp chữ `"bảng dữ liệu đấu thầu"` / `chương ii` tới trước `chương iii`, tối đa `45.000` ký tự).
  - **Cập nhật DB an toàn (`_update_tender_fields`):** Giới hạn đúng `max_lengths` theo từng cột DB (`100` / `255` / `500`), chỉ ghi đè `title` nếu tiêu đề mới dài hơn tiêu đề hiện tại (tránh trang bìa ngắt dòng đè mất tên đầy đủ), và tự quy đổi `"N năm"` / `"N tháng"` → `contract_duration_days`.
  - **Schema API (`schemas/tender.py`):** Bổ sung 3 trường `procuring_entity_address`, `selection_procedure`, `validity_period_days` vào `TenderResponse`.

### 2.4. Stage 1 Cache xuyên tài khoản & Lưu trữ DB chuẩn hóa (`persistence.py`, `c1f4a2e89d01`, `analyze.py`, `tenders.py`)
- **Migration `c1f4a2e89d01_add_reuse_and_canonical_keys.py`:** Thêm `extracted_requirements.req_code`, `extracted_requirements.canonical_key` (indexed), và `tender_documents.file_hash` (SHA-256, indexed).
- **`persistence.py` (`persist_analysis_tables`):** Ghi idempotent toàn bộ tiêu chí và cặp bằng chứng kèm điểm (`keyword_score`, `semantic_score`, `llm_score`, `final_score`) xuống 2 bảng quan hệ `extracted_requirements` và `evidence_matches` (bản gốc chỉ lưu cục JSON ở `tenders.ai_analysis_result` nên 2 bảng này luôn `0` dòng).
- **Tái sử dụng Stage 1 (`_find_cached_stage1`):** Khi gọi `POST /api/v1/tenders/{id}/analyze` (mặc định `force_refresh=false`), nếu chính gói đó hoặc bất kỳ gói nào có **cùng SHA-256 `file_hash`** đã phân tích xong Stage 1, hệ thống bỏ qua tải PDF và `run_understand` (`0.1s`), chỉ chạy Stage 2 trên HSNL của công ty mới (~45–60s).
- **API tra cứu mới (`analyze.py`):** `GET /tenders/{id}/requirements`, `GET /tenders/cache/by-hash/{file_hash}`, `GET /tenders/requirements/by-key/{canonical_key}`.

### 2.5. Canonical Taxonomy Tiếng Việt (`backend/app/agents/shared/canonical_taxonomy.py`)
- Phân loại mỗi tiêu chí HSMT thành `canonical_key`, `allowed_types` (lọc Qdrant `MatchAny`), `keywords` (nhóm từ đồng nghĩa/viết tắt như `DTBQ`, `NLTC`, `HĐTT`, `CCHĐXD`), `declaration_only`, `evaluation_only`.
- **Thay đổi quan trọng (`v2.1`):**
  - Không bỏ dấu toàn văn khi khớp các cụm dễ đụng nghĩa; dùng **regex word-boundary `\b` trên chuỗi gốc có dấu**.
  - **Ưu tiên tiêu đề đầu tiêu chí (`req_text[:200]`)** trước khi quét toàn văn, tránh câu boilerplate cuối đoạn (*"Nếu là nhà thầu liên danh..."*, *"vi phạm quy định..."*) kéo nhầm loại.
  - Sắp thứ tự ưu tiên: đưa `NHAN_SU_CHU_CHOT`, `THIET_BI`, `BAO_HANH_HOP_DONG`, `UY_TIN_THAU`, `NANG_LUC_SAN_XUAT`, `KHONG_TAM_NGUNG`, `PHUONG_PHAP_CHAM_GIA`, `THOA_THUAN_LIEN_DANH`, `GIAI_PHAP_KY_THUAT` lên trước `HD_TUONG_TU` và `DOI_TAC_THAU_PHU`.

### 2.6. Hybrid Retrieval & Kiểm tra Hạn Động (`capability_indexer.py`, `evidence_matching/graph.py`)
- `retrieve_evidence()` hỗ trợ lọc danh sách loại bằng chứng (`MatchAny`) và `score_threshold = 0.45`, kết hợp rerank `final_score = 0.70 * semantic + 0.30 * keyword >= 0.40`.
- Mở rộng `top_evidence` từ `3` lên **`8`** cho `NHAN_SU_CHU_CHOT`, `HD_TUONG_TU`, `THIET_BI` (không đánh rơi nhân sự có chứng chỉ nằm ở hạng 4–8).
- **Kiểm tra hạn chứng chỉ động (`capability_indexer.py`):** Tính `expiry_date < date.today()` khi build chunk để gắn cờ `ĐÃ HẾT HẠN` ngay cả khi DB vẫn ghi `status='valid'`.
- **Bối cảnh ngày hiện tại:** Tiêm `HÔM NAY LÀ: {today_iso}` vào prompt để chấm chuẩn năm tài chính `Y-1` và hạn chứng chỉ; chuẩn hóa rule *Uy tín HĐ* (không có HĐ lỗi nhưng ghi rõ cần Mẫu 07).

### 2.7. Kiểm toán Số học & Chấm điểm Minh bạch (`backend/app/agents/shared/deterministic_checks.py`)
- **`evaluate_financial_requirement()`:** Tính cứng bằng Python từ bảng `financials` (`year`, `revenue`, `equity`, `credit_line`, `audited`) cho 3 nhóm `BCTC_DTBQ` (doanh thu bình quân `N` năm), `BCTC_TSR` (tài sản ròng > 0 / ngưỡng VND), `NGUON_LUC_TC` (hạn mức tín dụng / vốn lưu động) — triệt tiêu hoàn toàn lỗi AI nhẩm sai số.
- **`detect_external_attachment()`:** Phát hiện tiêu chí dẫn chiếu tới tệp ngoài (`MỤC 3.pdf`, `.docx`, `file đính kèm`) và gắn `needs_attachment_parse=True` + `attachment_hint`.
- **`compute_win_probability()`:** Thay ước lượng `%` cảm tính của LLM bằng công thức minh bạch từ kết quả đối chiếu năng lực thực tế (`0.15..0.85`, hoặc `0.05` khi có tiêu chí `Không đạt` cứng), luôn gắn `confidence_level="low"` và `basis="scoring_model_no_history"`.

### 2.8. Đồng bộ Luồng Đánh giá lại (`reevaluate.py`, `tenders/[id]/page.tsx`)
- `reevaluate.py` tự **re-index Qdrant từ DB** trước khi đánh giá lại, hỗ trợ `?include_passed=true` (bắt cả tiêu chí từng `Đạt` bị hạ cấp do xóa/hết hạn chứng chỉ), dùng chung `canonical_taxonomy`, `deterministic_checks`, `compute_win_probability`, và gọi `persist_analysis_tables()`.
- Giao diện chi tiết gói thầu tách 2 nút rõ ràng: **Chỉ đối chiếu lại** (dùng cache Stage 1) và **Bóc lại PDF** (`?force_refresh=true`).

### 2.9. Bảo mật Multi-tenant & Sửa lỗi Frontend (`companies.py`, `tenders.py`, `analyze.py`, `company/page.tsx`, `tenders/[id]/page.tsx`)
- **Chặn IDOR (`403`):** Kiểm tra `company_id == current_user.company_id` trên toàn bộ route của `companies.py`, `tenders.py` (`_check_tender_access`), và `analyze.py`.
- **Frontend multi-tenant:** Đổi `company/page.tsx` và `settings/company/page.tsx` sang đọc `user?.company_id` thay vì luôn lấy `companies[0]`.
- **Sửa lỗi hydration UI:** Đổi `<button>` bọc ngoài accordion trong `MatchingTab` (`tenders/[id]/page.tsx`) sang `<div role="button" tabIndex={0}>` để không lồng `<button>` với `<SourceButton>`.

### 2.10. Hạ tầng Docker & Script đóng gói (`docker-compose.yml`, `docker-compose.full.yml`, `START_BIDFUSION.bat`)
- Đổi image `minio/minio:latest` (đã bị gỡ khỏi Docker Hub) sang **`cgr.dev/chainguard/minio:latest`**.
- Gộp Postgres 16 vào `docker-compose.full.yml` với volume cục bộ và script khởi động `START_BIDFUSION.bat` / `STOP_BIDFUSION.bat`.

---

## 3. Hồ sơ Các lỗi Thực tế Đã gặp & Cách xử lý

Toàn bộ các lỗi dưới đây được phát hiện qua kiểm toán từng tiêu chí một (**67/67 cases** trên 5 lĩnh vực + **26 cases** trên 2 E-HSMT chạy mới hoàn toàn):

| Mã | Triệu chứng thực tế | Nguyên nhân gốc | Cách đã sửa & Kết quả |
| --- | --- | --- | --- |
| `BUG-01` | Tiêu chí *Giải pháp kỹ thuật (35 điểm)* bị gán nhầm cam kết pháp lý và bỏ qua | `normalize_vi("có phân công")` → `"co phan"` trùng chuỗi con `"cổ phần"` | Đổi sang regex `\b` có dấu trong `canonical_taxonomy.py` (đã fix). |
| `BUG-02` | Tiêu chí *4 nhân sự chủ chốt* chỉ kéo 3 Hợp đồng; *Bảo hành* & *NL sản xuất* bị gán thành *Đối tác liên danh* | `HD_TUONG_TU` đứng trước `NHAN_SU_CHU_CHOT`; câu mẫu `"liên danh"` ở cuối đoạn đánh lừa rule | Ưu tiên tiêu đề `req_text[:200]`, sắp lại thứ tự rule, lọc boilerplate (đã fix `20/20` ca). |
| `BUG-03` | Nhân sự có đúng chứng chỉ `AWS Solutions Architect Pro` bị đánh rớt | `top_evidence = ranked[:3]` cắt mất ứng viên đứng thứ 4–8 | Nâng `top_evidence` lên `8` cho nhân sự, hợp đồng, thiết bị (đã fix). |
| `BUG-04` | Cùng 1 gói, `TC-008/010` dùng `BCTC 2025` Đạt, nhưng `TC-009` báo `2025/2026` là *"năm tương lai"* | Không truyền `current_date` cho LLM và giao phép tính DTBQ cho LLM | Tiêm `today_iso` + chuyển `BCTC_DTBQ`, `BCTC_TSR`, `NGUON_LUC_TC` sang `deterministic_checks.py` (đã fix). |
| `BUG-05` | `estimated_value` và `procuring_entity` trống ở cả `5/5` gói | Thiếu `encoding="utf-8"` trên Windows + chỉ đọc 15K ký tự đầu Chương I | Đọc Trang bìa + Chương II (`_slice_cover_and_chapter2`) + mở đủ field ở `TenderResponse` (đã fix). |
| `BUG-06` | Đăng nhập công ty A vẫn xem/sửa được `VNPT Technology` hoặc gói thầu công ty B | Thiếu kiểm tra `company_id` ở BE & FE dùng `companies[0]` | Thêm kiểm tra `403` trên mọi route & dùng `user.company_id` (đã fix). |
| `BUG-07` | Chứng chỉ ISO hết hạn từ `2026-06` vẫn được AI chấm hợp lệ ở `2027-01` | DB giữ `status='valid'`, indexer không kiểm tra hạn với ngày hiện tại | Tính động `expiry_date < today` gắn `ĐÃ HẾT HẠN` trong `capability_indexer.py` (đã fix). |
| `BUG-08` | Sau khi bấm `Đánh giá lại`, kết quả JSON và bảng `evidence_matches` lệch nhau | `reevaluate.py` bỏ qua `canonical_taxonomy` và không gọi `persist_analysis_tables()` | Đồng bộ `reevaluate.py` dùng chung taxonomy, deterministic checks & persistence (đã fix). |
| `BUG-09` | Gói mới đạt một phần đã bị gắn `confidence="high"` với `%` cảm tính | LLM tự bịa độ tin cậy và tỷ lệ thắng không có cơ sở | Dùng `compute_win_probability()` (`basis="scoring_model_no_history"`, `confidence="low"`) (đã fix). |
| `BUG-10` | Cùng tiêu chí *Uy tín HĐ* nhưng lúc chấm Đạt, lúc chấm Chưa đủ căn cứ | Prompt không thống nhất quy tắc Mẫu 07 | Chuẩn hóa 1 quy tắc thống nhất toàn hệ thống (đã fix). |
| `BUG-11` | Đoạn giải thích *Phương pháp chấm giá thấp nhất* bị tính thành `gap` thiếu hồ sơ | Không phân biệt tiêu chí năng lực vs công thức xét giá | Thêm `PHUONG_PHAP_CHAM_GIA` (`evaluation_only=True`, `gap=None`) (đã fix). |
| `BUG-12` | Tiêu chí tham chiếu sang `MỤC 3.pdf` / file `.docx` ngoài không báo cho user | Chưa có cờ phát hiện tệp đính kèm | Thêm `detect_external_attachment()` gắn `needs_attachment_parse=True` (đã gắn cờ; chưa auto-parse file ngoài). |
| `BUG-13,14` | *"Không trong trạng thái bị tạm ngừng..."* kéo rác; rớt về `KY_THUAT_CHUNG` khi thiếu `group` | Thiếu rule `KHONG_TAM_NGUNG` & phụ thuộc nhãn `group` | Thêm rule tường minh trong `canonical_taxonomy.py` (đã fix). |
| `BUG-15` | Lỗi pipeline crash khi Google quá tải `503` hoặc cắt JSON | Cooldown nhầm API key khi gặp `503`; `max_tokens=4000` cho TOC bị thinking tokens nuốt | Tách key error vs `503`, model cooldown `120s`, JSON mode + `16000` tokens (đã fix). |
| `BUG-16` | Hydration error trên trình duyệt ở trang chi tiết gói thầu | `<button>` bọc ngoài chứa `<SourceButton>` (cũng là `<button>`) | Chuyển thẻ ngoài sang `<div role="button" tabIndex={0}>` (đã fix). |

---

## 4. Bộ dữ liệu HSNL Tổng hợp & Kiểm thử Đa lĩnh vực (Đóng gói sẵn)

Bản gốc hiện chưa có bộ dữ liệu doanh nghiệp giả định chuẩn theo 5 lĩnh vực đấu thầu Việt Nam. Toàn bộ bộ dữ liệu sạch (đã rà soát **0 chứa API key/secret**) được đặt tại:
- Script nạp idempotent: [backend/scripts/seed_synthetic_hsnl.py](backend/scripts/seed_synthetic_hsnl.py)
- Thư mục dữ liệu & báo cáo: [backend/data/hsnl_synthetic/](backend/data/hsnl_synthetic/)

### 4.1. Cấu trúc dữ liệu & 5 Công ty giả định (không Look-ahead Bias)
- **`core_schema.json`**: Chuẩn hóa hồ sơ năng lực thành 3 tầng (*Tầng Core dùng chung mọi gói*, *Tầng Domain-Core theo lĩnh vực*, *Tầng Variable theo từng gói cụ thể*).
- **`survey_10_ehsmt.json`**: Khảo sát cục bộ 10 E-HSMT thật (1.621 trang, 0 token LLM) để rút ra các quy luật chuẩn.
- **`expected_matches_ke_ltt.json`**: Bộ Ground Truth **39 cặp** (`13` tiêu chí × `3` công ty) cho gói Xây lắp `IB2600473228-00`.
- **5 Hồ sơ Doanh nghiệp bao phủ đủ 5 lĩnh vực tầng 1:**

| Lĩnh vực | Tài khoản demo (`password` trong `seed_synthetic_hsnl.py`) | Doanh nghiệp | File JSON |
| --- | --- | --- | --- |
| **Xây lắp (`XL`)** | `xaylap@bidfusion.ai` | **Minh Phát JSC** (Thủy lợi & Hạ tầng) | `company_construction_minhphat.json` |
| **Hàng hóa (`HH`)** | `admin@bidfusion.ai` | **VNPT-IT** (Thiết bị mạng & CNTT) | `company_it_vnpt.json` |
| **Phi tư vấn (`PTV`)** | `phituvan@bidfusion.ai` | **VietService Cloud** (Dịch vụ Cloud) | `company_nonconsulting_vietservice.json` |
| **Tư vấn (`TV`)** | `tuvan@bidfusion.ai` | **Alpha Consulting** (Tư vấn TK & Thẩm tra) | `company_consulting_alpha.json` |
| **Hỗn hợp (`HHop`)** | `honhop@bidfusion.ai` | **Trường An EPC** (Cơ điện & Năng lượng) | `company_mixed_truongan.json` |

### 4.2. Cách nạp vào hệ thống trên máy đích
```powershell
cd backend
uv run alembic upgrade head
uv run python scripts/seed_synthetic_hsnl.py            # dry-run kiểm tra schema & ground truth
uv run python scripts/seed_synthetic_hsnl.py --apply    # nạp vào Postgres (idempotent)
```
*(Sau đó mở Web UI bằng 5 tài khoản trên hoặc gọi `POST /api/v1/companies/{id}/reevaluate-all` / upload E-HSMT để chạy đối chiếu Qdrant + LLM.)*

### 4.3. Kết quả kiểm chứng thực tế trên 7 E-HSMT thật
- **5 gói gốc (`XL, HH, PTV, TV, HHop`)** đã cập nhật đầy đủ Chương II (`ebdl_ch2_5_tenders.json`), tính toán tài chính cứng (`fin_det`), cờ đính kèm ngoài (`att_flags`), và `scoring_model_no_history`:
  - `XL` (`IB2600473228-00`): `8 Đạt / 0 K.Đạt / 5 Chưa đủ`, `win = 0.66`
  - `HH` (`IB2600632897-01`): `4 Đạt / 0 K.Đạt / 11 Chưa đủ`, `win = 0.40`
  - `PTV` (`IB2600628635-00`): `5 Đạt / 0 K.Đạt / 7 Chưa đủ`, `win = 0.59`
  - `TV` (`IB2600645438-00`): `3 Đạt / 0 K.Đạt / 8 Chưa đủ`, `win = 0.41`
  - `HHop` (`IB2600649130-00`): `6 Đạt / 0 K.Đạt / 10 Chưa đủ`, `win = 0.53`
- **2 gói mới chạy toàn trình sau khi sửa lỗi (`v2.3`):**
  - `XL mới` (`IB2600644938-00` — Đường giao thông Nam Lý trên Minh Phát JSC chuyên Thủy lợi): `2 Đạt / 4 K.Đạt / 8 Chưa đủ`, `win = 0.05` — bắt chính xác thiếu DTBQ (`11.97 tỷ < 21.53 tỷ`), thiếu HĐ giao thông thứ 2, sai chuyên ngành Chỉ huy trưởng, thiếu 11 thiết bị đường nhựa, công suất máy ủi `52kW < 75CV` (`new_xl_namly_audit.json`).
  - `TV mới` (`IB2600647644-00` — Thiết kế VKS Vĩnh Long trên Alpha Consulting): `3 Đạt / 0 K.Đạt / 9 Chưa đủ`, `win = 0.45` — đọc chuẩn Chương II, tính đúng `Y-1` thuế, kéo đúng GPKD + chứng chỉ hạng II và chỉ ra đúng thiếu chứng chỉ hành nghề Thiết kế (`new_tv_vksvinhlong_audit.json`).

---

## 5. Lộ trình Port sang Repo Gốc & Việc còn mở cho giai đoạn sau

### Thứ tự port khuyến nghị sang `C:\Users\phong tran\Documents\GitHub\BidFusion-AI`
1. **Batch 1 — Hạ tầng & DB:** `config.py`, `llm_client.py`, `rag_indexer.py`, `cost_tracker.py`, migration `c1f4a2e89d01`, `models/requirement.py`, `models/tender.py`, `persistence.py`.
2. **Batch 2 — Stage 1 & Chương II:** `toc_extractor.py`, `requirement_extractor.py`, `pipeline/graph.py`, `schemas/tender.py`, `analyze.py`, `tenders.py`.
3. **Batch 3 — Stage 2, Bảo mật & UI:** `canonical_taxonomy.py`, `deterministic_checks.py`, `capability_indexer.py`, `evidence_matching/graph.py`, `reevaluate.py`, `companies.py`, `schemas/company.py`, `company/page.tsx`, `tenders/[id]/page.tsx`.
4. **Batch 4 — Bộ HSNL & Test:** `backend/data/hsnl_synthetic/*` và `backend/scripts/seed_synthetic_hsnl.py`.

### Các điểm nhỏ còn mở cho giai đoạn tiếp theo
1. Phân loại các câu tổng hợp ngưỡng điểm kỹ thuật tối thiểu (ví dụ *"Tổng cộng điểm kỹ thuật: 100 điểm. Mức điểm yêu cầu tối thiểu là 70 điểm..."* như `TC-011` ở gói `TV mới`) sang nhóm `evaluation_only` để không tạo `gap` phụ.
2. Tự động đọc nội dung bên trong file đính kèm ngoài (khi user upload thêm file `MỤC 3.pdf` / `.docx` kỹ thuật).
3. Gộp tiêu chí bảo hành trùng điều kiện thương mại vs nhà sản xuất ở gói Hàng hóa.
4. Triển khai bộ giải tối ưu tổ hợp gói thầu (OR-Tools) nếu khôi phục Stage 3.
