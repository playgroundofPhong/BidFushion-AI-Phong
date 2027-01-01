# Hướng dẫn chạy BidFusion AI trên ổ `E:` (đã chuyển sang Gemini Embedding)

Toàn bộ mã nguồn, dữ liệu Docker (`postgres`, `qdrant`, `redis`, `minio`) và cache (`uv`, `npm`) đều được gói gọn trong **`E:\BidFusion-AI`** để không làm đầy ổ `C:`.

## Các thay đổi đã thực hiện
- **Chuyển Embedding từ Azure (`text-embedding-3-large`) sang Gemini (`gemini-embedding-001`, `3072` chiều):**
  - `backend/app/config.py`: thêm `GEMINI_EMBED_MODEL`, `GEMINI_EMBED_DIM`, alias `GEMINI_API_KEY`.
  - `backend/app/agents/shared/rag_indexer.py`: thay lệnh gọi Azure bằng `google-genai` `client.models.embed_content(...)` (batch ≤ 100).
  - `backend/app/agents/shared/embeddings.py`: thay placeholder `OpenAIEmbeddings` bằng `GeminiEmbeddings`.
  - `backend/app/agents/shared/cost_tracker.py`: bổ sung cấu hình giá cho `gemini-embedding-001`.
  - `backend/app/agents/shared/vector_store.py`: mặc định `vector_size` lấy từ `settings.GEMINI_EMBED_DIM`.
  - `backend/app/agents/shared/llm_client.py`: hỗ trợ fallback `GEMINI_API_KEY`.
- **Gom PostgreSQL 16 vào Docker:** tạo `docker-compose.full.yml` lưu toàn bộ data tại `E:\BidFusion-AI\docker-data\`.

## 3 bước chạy lần đầu
1. **Điền Gemini API key vào `E:\BidFusion-AI\.env`:**
   Mở file `E:\BidFusion-AI\.env`, dán key vào dòng `API_KEY=<YOUR_GEMINI_KEY>` (không cần `AZURE_DI_*` nữa).
   *(Lưu ý: kiểm tra model trong `backend/app/agents/shared/llm_client.py` nếu key của bạn dùng `gemini-2.5-flash` thay vì `gemini-3.5-flash`.)*
2. **Cài Docker Desktop (nếu chưa có) & trỏ ổ đĩa ảo sang `E:`:**
   ```powershell
   winget install Docker.DockerDesktop
   ```
   Sau khi mở Docker Desktop: **Settings → Resources → Disk image location → `E:\DockerData` → Apply & Restart**.
3. **Chạy 1 click:** Nhấp đúp **`E:\BidFusion-AI\START_BIDFUSION.bat`**
   - Frontend: http://localhost:3000
   - Backend API Docs: http://localhost:8000/docs
   - Dừng hệ thống: **`E:\BidFusion-AI\STOP_BIDFUSION.bat`**

## Chia sẻ link public (tùy chọn)
Khi app đang chạy trên `:3000`:
```powershell
winget install Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:3000
```
