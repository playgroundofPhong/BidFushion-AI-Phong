# CHANGES_VS_UPSTREAM — So sánh `E:\BidFusion-AI` với bản gốc (`fbc7771`)

> **Repo gốc:** `C:\Users\phong tran\Documents\GitHub\Bidfusion-vnpt` (commit **`7340d50`** — `tieumaitieumai/Bidfusion-vnpt`)
> **Bản triển khai ổ E:** `E:\BidFusion-AI`
> **Phiên bản hiện tại:** **`v2.3-det-fixes`** *(xem lịch sử phiên bản ở mục 6 cuối tài liệu)*
> **Ngày cập nhật:** `2027-01-01`

Tài liệu này liệt kê **toàn bộ khác biệt** giữa bản đang chạy tại `E:\BidFusion-AI` và bản gốc `7340d50` sau khi merge, kèm **lý do** để dễ review code / merge ngược lên repo chính khi cần.

---

## 0. Đã merge từ `Bidfusion-vnpt` (`fbc7771..7340d50`)
- **Backend:** `requirement_extractor.py` (bóc tách toàn diện `documents_required`, `technical_specs`, `commercial_terms`, nhóm tiêu chí con thành đoạn văn, giữ nguyên văn `raw_text`, `max_tokens=32K`), `toc_extractor.py` (Gemini + quét heading toàn file), `capability_items.py` + `router.py` (CRUD thêm/sửa/xóa hồ sơ năng lực), `rate_limiter.py` (`5 → 20/giờ`), `analyze.py` (reset AI-generated activities khi phân tích lại), `llm_client.py` (mặc định `gemini-3.5-flash`, `V Pro → gemini-3.8-flash`, thêm `gemini-2.5-pro`).
- **Dọn dead code:** xóa `agents/document/`, `agents/portfolio/`, `understanding/nodes/`, `evidence_matching/nodes/`, `embeddings.py`, `vector_store.py`, `evidence_matcher.py`, `field_extractor.py`, `rule_engine.py`, `llm_gateway.py`, `pdf_processor.py`, `callbacks.py`, `frontend/.../results/page.tsx`.
- **Frontend:** MVP tổng quan, phân trang, CRUD hồ sơ năng lực, click tiêu chí scroll PDF + search highlight, ẩn màn ngoài MVP (`capability.tsx`, `charts.tsx`, `overview-cards.tsx`, `paginated.tsx`, `results-section.tsx`, `features.ts`).

---

## 1. Hạ tầng & Chuyển đổi Embedding (Azure → Gemini)

| File | Thay đổi so với bản gốc | Lý do |
| --- | --- | --- |
| `backend/app/config.py` | Thêm `GEMINI_API_KEY`, `API_KEY_BACKUP`, **`GEMINI_API_KEYS`** (danh sách cách nhau bởi dấu phẩy), `GEMINI_EMBED_MODEL` (`gemini-embedding-001`), `GEMINI_EMBED_DIM` (`3072`), property `gemini_api_keys` (gộp & khử trùng) & `gemini_api_key`. | Dùng chung Gemini API cho cả LLM + Embedding (không cần Azure key); hỗ trợ pool nhiều key (hiện đang nạp **4 key**) tự động xoay khi chạm rate limit. |
| `backend/app/agents/shared/rag_indexer.py` | Thay Azure `text-embedding-3-large` bằng `google-genai` `client.models.embed_content(..., output_dimensionality=3072)`, chia batch `≤100`, **tái sử dụng shared multi-key rotator** từ `llm_client.py` (chỉ cooldown key `60s` khi lỗi `429 / quota / 401 / 403`; riêng lỗi `503`/transient **không cooldown key**, tự backoff retry `2s → 4s`). | Chạy không cần Azure key, giữ nguyên kích thước vector `3072` tương thích Qdrant, dùng chung trạng thái cooldown với LLM và không khóa nhầm key khi Google quá tải tạm thời. |
| `backend/app/agents/shared/cost_tracker.py` | Thêm mục giá `gemini-embedding-001`, `gemini-3.1-flash-lite`, `gemini-3.6-flash`, `gemini-3.7-flash` (và giữ `2.5-*` dự phòng) vào `PRICING`. | Tránh fallback nhầm bảng giá Azure/mặc định khi log chi phí model embedding hoặc model fallback. |
| `docker-compose.yml` & `docker-compose.full.yml` | Đổi `minio/minio:latest` → **`cgr.dev/chainguard/minio:latest`** (bỏ healthcheck `mc`). Thêm `docker-compose.full.yml` gộp luôn **PostgreSQL 16** lưu tại `E:\BidFusion-AI\docker-data\`. | `minio/minio` đã bị gỡ khỏi Docker Hub (`pull access denied`). Gom Postgres vào Docker để không tốn dung lượng ổ `C:`. |
| `frontend/next.config.ts` | Thêm `allowedDevOrigins: ["*.trycloudflare.com", ...]`. | Cho phép truy cập chế độ `next dev` qua Cloudflare Quick Tunnel từ máy khác mà không lỗi origin. |
| `START_BIDFUSION.bat`, `STOP_BIDFUSION.bat`, `README_RUN_E.md` | File mới đóng gói chạy 1 click trên ổ `E:` (tự đặt `UV_CACHE_DIR`, `npm_config_cache` về `E:\BidFusion-AI\.cache\`). | Tránh làm đầy ổ `C:` đang còn ít dung lượng trống. |

---

## 2. Sửa lỗi SmartBot & Dự phòng LLM

| File | Thay đổi so với bản gốc | Lý do |
| --- | --- | --- |
| `backend/app/agents/shared/llm_client.py` | (1) Khử trùng tiền tố `Bearer ` trong `Authorization` header.<br>(2) Thêm **shared thread-safe Gemini key rotator** (`iter_gemini_keys`, `mark_gemini_key_success`, `mark_gemini_key_cooldown`, `is_key_error`, `is_quota_error`, `is_transient_model_error`, `is_model_not_found_error`, cooldown `60s`) và **model-level cooldown `120s`** (`mark_gemini_model_cooldown`) dùng chung cho `_call_gemini()` và `rag_indexer._embed_texts()`.<br>(3) **Tách rõ lỗi key (`429/401/403`) vs lỗi server (`503/500/504`) vs lỗi model ngừng hỗ trợ (`404`)**: lỗi key mới cooldown key; lỗi `503` **không cooldown key**, tự **backoff retry `2s → 4s` (+ jitter)** tối đa 2 lần rồi cooldown model `120s` và **auto model fallback** bằng toàn **model `3.x` đã test sống** (`gemini-3.5-flash → gemini-3.6-flash → gemini-3.5-flash-lite → gemini-3.1-flash-lite`; `2.5-*` trả `404` nên map `gemini-2.5-pro → gemini-3.8-flash`). Log chi phí ghi đúng `used_model`, `thought` tokens / `finish_reason`.<br>(4) **Native JSON mode** (`response_mime_type="application/json"`) + `_parse_json_with_repair()` + **retry 1 lần nâng `max_tokens` (`≥16000`)** khi `JSONDecodeError`.<br>(5) `call_llm()` tự fallback **`SmartBot → Gemini`** khi SmartBot lỗi hoặc trả chuỗi rỗng. | **Fix bug thật HTTP 401**, **fix `503 UNAVAILABLE` / `404 NOT_FOUND`**, **model cooldown `120s`**, và **fix cắt cụt JSON** do `thinking` tokens. |
| `backend/app/agents/shared/requirement_extractor.py` | Đổi điều kiện `has_toc = bool(toc_data and toc_data.get("cau_truc"))`. | Không vứt bỏ TOC đã bóc khi PDF không có trang mục lục riêng (`co_muc_luc=false`). |
| `backend/app/agents/pipeline/graph.py`, `state.py`, `backend/app/api/v1/analyze.py` | (1) Tự phát hiện **cache Stage 1** (cùng gói hoặc **cùng SHA-256 `file_hash` xuyên công ty**), bỏ qua tải PDF & `run_understand`, tái sử dụng `toc`, `requirements`, `documents_required`, `technical_specs`, `commercial_terms` để chỉ chạy Stage 2 (`run_verify`). Hỗ trợ `?force_refresh=true`.<br>(2) `POST /tenders/{id}/reevaluate?include_passed=true` và `POST /companies/{id}/reevaluate-all?include_passed=true`. | Tiết kiệm >90% thời gian & token (thực chứng `Kè LTT` giảm từ `~11 phút` xuống **`50.4s`**, `run_understand_total=0.1s`, `$0.0025`). |
| `backend/app/agents/shared/reevaluate.py` & `frontend/src/app/(dashboard)/tenders/[id]/page.tsx` | (1) Tự **re-index Qdrant từ DB** trước khi `reevaluate` và hỗ trợ `include_passed=True` (bắt cả tiêu chí từng `Đạt` bị `downgraded` do chứng chỉ hết hạn/xóa).<br>(2) Trên UI chi tiết gói thầu đã phân tích, tách 2 nút: **Chỉ đối chiếu lại** (dùng cache Stage 1) và **Bóc lại PDF** (`?force_refresh=true`). | Đảm bảo sửa HSNL trực tiếp trên UI luôn phản ánh ngay khi đối chiếu lại. |
| `backend/app/agents/shared/toc_extractor.py` | Nâng `max_tokens: 4000 → 16000`; rút gọn `_build_heading_scan()` (bỏ dòng bảng `|`, cắt heading `≤160` ký tự). | Ngăn thinking tokens cắt cụt JSON mục lục ở `extract_toc` và giảm mạnh kích thước prompt (`~144K` chars cho 163 trang). |
| `backend/app/api/v1/monitoring.py` | `get_step_provider()` tự fallback về `"gemini"` nếu `SMARTBOT_ACCESS_TOKEN` hoặc `SMARTBOT_BOT_ID` chưa cấu hình. | Tránh crash pipeline ở máy dev chưa điền key SmartBot. |
| `.env.example` | Thêm `GEMINI_API_KEYS=`, `API_KEY_BACKUP=`, `GEMINI_EMBED_MODEL=`, `GEMINI_EMBED_DIM=`; đánh dấu Azure là legacy/optional. | Cập nhật tài liệu cấu hình chính xác (không chứa secret thật). |

---

## 3. Lưu trữ DB tái sử dụng output HSMT *(mới thêm)*

| File | Thay đổi so với bản gốc | Lý do |
| --- | --- | --- |
| `backend/alembic/versions/c1f4a2e89d01_add_reuse_and_canonical_keys.py` | Migration mới thêm:<br>- `extracted_requirements.req_code` (`VARCHAR(40)`)<br>- `extracted_requirements.canonical_key` (`VARCHAR(80)`, indexed)<br>- `tender_documents.file_hash` (`VARCHAR(64)`, indexed) | Cho phép truy vấn/tái sử dụng tiêu chí chéo giữa nhiều gói thầu theo `canonical_key` và phát hiện file PDF trùng theo SHA-256 (`file_hash`). |
| `backend/app/models/requirement.py` | Thêm `req_code`, `canonical_key` vào model `ExtractedRequirement`. | Đồng bộ ORM với migration trên. |
| `backend/app/models/tender.py` | Thêm `file_hash` vào model `TenderDocument`. | Đồng bộ ORM với migration trên. |
| `backend/app/agents/shared/persistence.py` *(mới)* | Hàm `persist_analysis_tables()` ghi idempotent từng tiêu chí & cặp bằng chứng kèm điểm (`keyword_score`, `semantic_score`, `llm_score`, `final_score`) xuống `extracted_requirements` + `evidence_matches`. | Bản gốc chỉ lưu cục JSON vào `tenders.ai_analysis_result` nên **2 bảng quan hệ luôn `0 rows`**, không query/tái sử dụng được. |
| `backend/app/agents/pipeline/graph.py` | `node_save_results()` gọi `persist_analysis_tables()` trong cùng transaction. | Tự động điền 2 bảng chuẩn mỗi khi phân tích xong 1 gói. |
| `backend/app/api/v1/tenders.py` | (1) `upload_tender_document()` tính SHA-256 lưu vào `file_hash` và trả thêm `cached_from_tender_id` nếu PDF trùng gói đã phân tích.<br>(2) `delete_tender()` xóa thêm `evidence_matches` → `extracted_requirements` trước khi xóa `tenders`. | Hỗ trợ tái sử dụng cache khi upload trùng file; tránh lỗi khóa ngoại FK khi xóa gói nháp đã có dữ liệu bóc tách. |
| `backend/app/api/v1/analyze.py` | Thêm 3 API mới:<br>- `GET /api/v1/tenders/{id}/requirements`<br>- `GET /api/v1/tenders/cache/by-hash/{file_hash}`<br>- `GET /api/v1/tenders/requirements/by-key/{canonical_key}` | Phục vụ tra cứu chuẩn hóa từ DB và tái sử dụng tiêu chí/chứng từ giữa các gói thầu. |

---

## 4. Hybrid Evidence Matching & Canonical Taxonomy *(mới thêm)*

| File | Thay đổi so với bản gốc | Lý do |
| --- | --- | --- |
| `backend/app/agents/shared/canonical_taxonomy.py` *(mới)* | Bộ quy tắc chuẩn hóa tiếng Việt (`normalize_vi`, `classify_requirement`, `SYNONYM_GROUPS`, `compute_keyword_score`, `compute_final_score = 0.70*semantic + 0.30*keyword`). Đã bổ sung rule `THUE_NGHIA_VU`, mở rộng `UY_TIN_THAU` (bắt `"không hoàn thành do lỗi"`), và đưa `HD_TUONG_TU` lên trước `DOI_TAC_THAU_PHU` (kiểm chứng `13/13` tiêu chí `Kè LTT`). | Giải quyết trường hợp **tên chỉ mục hồ sơ năng lực khác tiêu chí HSMT** (đồng nghĩa / viết tắt: `DTBQ`, `NLTC`, `HĐTT`, `CCHĐXD`, `ISO 27001`, `Wi-Fi` / `wireless`…) và sửa 3 lỗi phân loại thật (`TC-005`, `TC-006`, `TC-010`). |
| `backend/data/hsnl_synthetic/*` & `backend/scripts/seed_synthetic_hsnl.py` *(mới)* | Khảo sát cục bộ 10 E-HSMT thật (`survey_10_ehsmt.json`), schema 3 tầng (`core_schema.json`), **5 hồ sơ doanh nghiệp giả định đa dạng không look-ahead bias bao phủ đủ 5 lĩnh vực tầng 1** (`VNPT-IT` HH, `Minh Phát JSC` XL, `Alpha Consulting` TV, `VietService Cloud` PTV, `Trường An EPC` HHop), **4 tài khoản demo mới** (`xaylap@`, `tuvan@`, `phituvan@`, `honhop@` / `demo123456`), báo cáo chạy thực **5/5 gói `ANALYZED`** (`run_5_domains_report.json`), và 5 collection Qdrant. | Lưu sẵn đầy đủ output phân tích AI thật ở từng tài khoản riêng biệt để mở UI xem lại ngay. |
| `backend/app/agents/shared/capability_indexer.py` | `retrieve_evidence()` hỗ trợ `evidence_type_filter` dạng **list (`MatchAny`)** và **`score_threshold`**. `build_evidence_chunks()` bổ sung embed `settings.enterprise_size_vi`, `settings.tax_clearance`, `financials.credit_line`, `financials.total_assets`, `relevant_keywords`, `personnel.qualification`/`projects_participated`, và `equipment.capacity`. | Chặn việc Qdrant ép lấy dữ liệu sai loại; đảm bảo đối chiếu được đủ các trường mới của 3 hồ sơ HSNL (`credit_line`, `cấp DN`, `thuế`, `máy đào m³`…). |
| `backend/app/api/v1/companies.py`, `backend/app/schemas/company.py`, `frontend/src/app/(dashboard)/company/page.tsx`, `frontend/src/app/(dashboard)/settings/company/page.tsx` | (1) Cô lập `GET /api/v1/companies` và các route `/{company_id}/*` theo `current_user.company_id` (trả `403` nếu truy cập công ty khác).<br>(2) Frontend dùng `user?.company_id` thay vì luôn lấy `companiesQuery.data?.[0]?.id`.<br>(3) Thêm `credit_line` vào `FinancialResponse`. | **Fix bug thật multi-tenant**: đăng nhập `tuvan@bidfusion.ai` / `xaylap@bidfusion.ai` trước đó vẫn hiển thị và gọi API sửa nhầm vào `VNPT Technology`. |
| `backend/app/agents/evidence_matching/graph.py` | (1) Tiêu chí thuần cam kết pháp lý (`BAO_DAM_CANH_TRANH`, `KHONG_CAM_THAU`, `KHONG_HINH_SU`) trả thẳng `Chưa đủ căn cứ` (không ghép HĐ/BCTC lạc đề).<br>(2) Lọc đúng `allowed_types` + ngưỡng `MIN_SEMANTIC_SCORE = 0.45`, `MIN_FINAL_SCORE = 0.40`.<br>(3) Xếp hạng hybrid (semantic + keyword/synonym) và đính kèm `canonical_key` + `matched_evidence` (đủ ID & điểm) vào kết quả. | **Fix bug thật `TC-003`**: trước đó gói `90eadcd2...` ghép *Hợp đồng mạng LAN* làm bằng chứng cho tiêu chí *“bảo đảm cạnh tranh”* rồi chấm `Đạt`. |

---

## 5. Ghi chú nhỏ chưa sửa (phát hiện khi chạy log Next.js)
- Log trình duyệt của `frontend/src/app/(dashboard)/tenders/[id]/page.tsx` báo `<button> cannot be a descendant of <button>` trong `MatchingTab` và cảnh báo Next 16 `instant-unrendered-segment` (không làm lỗi chức năng, nên tách PR riêng khi dọn UI).
- `backend/app/agents/portfolio/nodes/run_solver.py` vẫn là `greedy_stub` của bản gốc.
- `win_probability` ở `evidence_matching/graph.py` vẫn do LLM sinh trực tiếp `%`.

## Cách review / kiểm chứng nhanh
```powershell
cd E:\BidFusion-AI\backend
uv run alembic current          # phải ở revision c1f4a2e89d01
uv run pytest tests/ -v         # test cơ bản (nếu có DB test)
```
API kiểm tra nhanh sau khi đăng nhập (lấy JWT):
- `GET /api/v1/tenders/{id}/requirements`
- `GET /api/v1/tenders/requirements/by-key/HD_TUONG_TU`
- `GET /api/v1/tenders/cache/by-hash/{sha256}`

---

## 6. Lịch sử phiên bản sửa đổi (`Version Notes`)

| Phiên bản | Ngày | Nội dung chính |
| --- | --- | --- |
| **`v1.0`** | `2026-12-31` | Đóng gói `E:\BidFusion-AI`, chuyển Azure Embedding → Gemini `gemini-embedding-001` (`3072`), đổi MinIO Chainguard, fix SmartBot double `Bearer `, thêm DB reuse migration `c1f4a2e89d01`, `canonical_taxonomy.py` bản đầu. |
| **`v2.0`** | `2027-01-01` | Merge `Bidfusion-vnpt` (`7340d50`); pool **4 Gemini key** cooldown `60s` (gỡ `key#4` `403`); tách `503` backoff + **model cooldown `120s`** + fallback toàn model `3.x`; bật native JSON mode + `max_tokens=16000` cho TOC + fix `has_toc`; **Stage 1 cache xuyên tài khoản theo SHA-256**; nút **Chỉ đối chiếu lại** / **Bóc lại PDF**; cô lập `companies.py`/UI theo `user.company_id`; tạo **5 công ty × 5 lĩnh vực tầng 1** và chạy lưu sẵn `ANALYZED`. |
| **`v2.1-audit-fix`** | `2027-01-01` | Sửa lỗi kiểm toán **67/67 tiêu chí**: viết lại `canonical_taxonomy.py` (so khớp `\b` có dấu, ưu tiên tiêu đề `req_text[:200]`, thêm `KHONG_TAM_NGUNG`, `NANG_LUC_SAN_XUAT`, `PHUONG_PHAP_CHAM_GIA`, `THOA_THUAN_LIEN_DANH`, `GIAI_PHAP_KY_THUAT`, sửa thứ tự `NHAN_SU_CHU_CHOT`/`THIET_BI`/`BAO_HANH_HOP_DONG`/`UY_TIN_THAU` lên trước `HD_TUONG_TU`/`DOI_TAC_THAU_PHU` → **`20/20` lỗi phân loại được khắc phục**); cập nhật `evidence_matching/graph.py` (tiêm `NGÀY HIỆN TẠI`, nâng `top_evidence` lên `8` cho nhân sự/HĐ/thiết bị, xử lý `evaluation_only`, chuẩn hóa `win_probability_basis="expert_estimate_no_history"`); `capability_indexer.py` kiểm tra động hạn chứng chỉ (`ĐÃ HẾT HẠN`); đồng bộ `reevaluate.py` gọi `canonical_taxonomy` + `persist_analysis_tables()`; thêm chặn IDOR `403` trên `companies.py`/`tenders.py`/`analyze.py`; thêm `encoding="utf-8"` & `source_document` ở `pipeline/graph.py`; chạy lại Stage 2 (cache hit) cho cả 5 gói (`run_5_domains_v21_report.json`). |
| **`v2.2-ebdl-ch2`** | `2027-01-01` | Nâng cấp `_extract_tender_info_from_markdown()` ([pipeline/graph.py](backend/app/agents/pipeline/graph.py)) đọc **Trang bìa + toàn bộ Chương II (Bảng dữ liệu đấu thầu / E-BDL)** thay vì chỉ 15K ký tự đầu Chương I; bổ sung `_slice_cover_and_chapter2()`, cập nhật `_update_tender_fields()` ghi đủ `selection_procedure`, `evaluation_method`, `validity_period_days`, `contract_duration_days`, `warranty_period`, `submission_deadline`, `bid_security_amount`, `procuring_entity`, `funding_source` kèm cắt đúng độ dài cột DB; bổ sung 3 trường `procuring_entity_address`, `selection_procedure`, `validity_period_days` vào `TenderResponse` ([schemas/tender.py](backend/app/schemas/tender.py)). Đã trích & lưu Chương II thực tế cho cả **5/5 gói (`XL, HH, PTV, TV, HHop`)** (`ebdl_ch2_5_tenders.json`). |
| **`v2.3-det-fixes`** | `2027-01-01` | Thêm [deterministic_checks.py](backend/app/agents/shared/deterministic_checks.py) và tích hợp vào [evidence_matching/graph.py](backend/app/agents/evidence_matching/graph.py) + [reevaluate.py](backend/app/agents/shared/reevaluate.py): (1) Tính toán cứng `BCTC_DTBQ`, `BCTC_TSR`, `NGUON_LUC_TC` bằng Python (0 LLM math error); (2) Đánh dấu `needs_attachment_parse` khi tiêu chí dẫn chiếu file đính kèm ngoài (`MỤC 3.pdf`, `.docx`); (3) Thay ước lượng % cảm tính bằng `compute_win_probability()` (`basis="scoring_model_no_history"`, `confidence_level="low"`). Tại [pipeline/graph.py](backend/app/agents/pipeline/graph.py): không ghi đè tiêu đề dài bằng tiêu đề ngắn trang bìa và tự quy đổi `"N năm"` / `"N tháng"` → `contract_duration_days`. Tại [tenders/[id]/page.tsx](frontend/src/app/(dashboard)/tenders/[id]/page.tsx): sửa lỗi hydration `<button>` lồng trong `<button>` ở `MatchingTab`. |
