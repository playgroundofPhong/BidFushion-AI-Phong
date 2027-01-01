# BidFusion AI

**Nền tảng quản lý đấu thầu thông minh** — Phân tích HSMT, đối chiếu năng lực, tối ưu chiến lược đấu thầu với AI.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, shadcn/ui, Zustand, TanStack Query |
| Backend | FastAPI (Python 3.12), SQLAlchemy 2.x async, Pydantic v2 |
| Database | PostgreSQL 16 (33 tables) |
| Vector DB | Qdrant (semantic search, RAG) |
| Cache | Redis 7 |
| File Storage | MinIO (S3-compatible) |
| AI/LLM | VNPT SmartBot (task nhỏ) + Gemini Flash (task lớn), cấu hình per-step |
| Embeddings | Azure text-embedding-3-large (3072 dims) |
| AI Pipeline | LangGraph StateGraph (understand + verify sub-graphs) |
| PDF Routing | Multi-PDF upload, AI classify theo loại file |
| OCR | VNPT SmartReader (scanned PDFs), PyMuPDF (text-based PDFs) |

## Architecture

```
┌──────────────┐     ┌──────────────────────────────────────┐
│   Frontend   │────▶│          Backend (FastAPI)            │
│  (Next.js)   │     │                                      │
│  Port 3000   │     │  API Layer → Services → DAL → DB     │
└──────────────┘     │                                      │
                     │  AI Pipeline (LangGraph):            │
                     │  ┌─────────────────────────────────┐ │
                     │  │ UNDERSTAND sub-graph             │ │
                     │  │ PDF→Markdown→TOC→Requirements   │ │
                     │  ├─────────────────────────────────┤ │
                     │  │ VERIFY sub-graph                 │ │
                     │  │ Index Caps→Match Evidence→Win%  │ │
                     │  └─────────────────────────────────┘ │
                     └──────────┬───────────────────────────┘
                                │
         ┌──────────┬───────────┼───────────┬────────┐
         ▼          ▼           ▼           ▼        ▼
    PostgreSQL   Qdrant      Redis      MinIO    Gemini/Azure
     Port 5432  Port 6333   Port 6379  Port 9000   (Cloud)
```

## Core Features

### AI Analysis Pipeline
- **PDF → Markdown**: PyMuPDF (text-based) hoặc VNPT OCR (scanned), ~2s cho 130 trang
- **TOC + Requirement Extraction**: LLM trích xuất tiêu chí đánh giá với source page tracing
- **RAG Evidence Matching**: Embed năng lực DN → Qdrant → query từng yêu cầu → LLM đánh giá Đạt/Không đạt
- **Win Probability**: LLM tính xác suất trúng thầu dựa trên chi tiết từng tiêu chí

### Activity System (Việc cần làm)
- Auto-generate từ AI gaps (tiêu chí không đạt → tạo todo items)
- 3 completion modes: upload tài liệu, ghi chú, check đơn giản
- Upload flow: AI suggest mô tả + validate mismatch
- Weighted progress tracking (tiêu chí bắt buộc weight=3, chấm điểm weight=1)

### Cascade Re-evaluation
- Hoàn thành activity → embed evidence mới vào Qdrant
- Re-evaluate tiêu chí cụ thể trong gói thầu hiện tại
- Cascade sang tất cả gói thầu ANALYZED khác của company
- Tính lại win probability với context đầy đủ
- Nút "Đánh giá lại" (per tender) + "Quét lại tất cả" (per company)

### Capability Changelog (Lịch sử HSNL)
- Log mọi thay đổi HSNL: upload tài liệu, bổ sung bằng chứng, manual trigger
- Timeline UI trên company page với chi tiết re-evaluation results
- Hiển thị tiêu chí nào nâng hạng (Không đạt → Đạt)

### Tender Lifecycle
- Upload HSMT PDF → AI phân tích → Đối chiếu → Việc cần làm → Deactivate/Reactivate
- Deactivate kèm lý do, ẩn khỏi danh sách mặc định, có thể theo dõi lại

## Prerequisites

- Python 3.12+
- Node.js 18+
- Docker & Docker Compose
- PostgreSQL 16+ (local or Docker)
- uv (Python package manager): `brew install uv` or `pip install uv`

## Quick Start

### 1. Clone & configure

```bash
git clone <repo-url>
cd MVP_MoiThau
cp .env.example .env
```

Edit `.env` and fill in:
```
POSTGRES_PASSWORD=your_password
DATABASE_URL=postgresql+asyncpg://bidfusion:your_password@localhost:5432/bidfusion
DATABASE_URL_SYNC=postgresql://bidfusion:your_password@localhost:5432/bidfusion
JWT_SECRET_KEY=generate_random_64_char_string
MINIO_ROOT_PASSWORD=your_minio_password
API_KEY=your_gemini_api_key
AZURE_DI_ENDPOINT=your_azure_endpoint
AZURE_DI_KEY=your_azure_key
```

### 2. Start infrastructure

```bash
# Start Qdrant, Redis, MinIO
docker compose up -d

# Verify
curl http://localhost:6333/collections  # Qdrant
docker exec bidfusion-redis redis-cli ping  # Redis
curl http://localhost:9000/minio/health/live  # MinIO
```

### 3. Setup PostgreSQL

If using local PostgreSQL:
```bash
psql -U postgres -c "CREATE USER bidfusion WITH PASSWORD 'your_password';"
psql -U postgres -c "CREATE DATABASE bidfusion OWNER bidfusion;"
psql -U postgres -c "CREATE DATABASE bidfusion_test OWNER bidfusion;"
```

### 4. Backend setup

```bash
cd backend
uv sync                          # Install dependencies
uv run alembic upgrade head      # Run migrations (creates 33 tables)
uv run python -m app.scripts.seed_admin      # Create admin user
uv run python -m app.scripts.seed_demo       # Seed demo data (VNPT-IT + 5 tenders)
uv run python -m app.scripts.seed_ai_tasks   # Seed AI task configs
uv run python -m app.scripts.seed_pdfs       # Upload demo PDFs to MinIO
```

### 5. Frontend setup

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1" > .env.local
npm run build  # Verify build passes
```

### 6. Run

```bash
# Terminal 1: Backend
cd backend
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Frontend
cd frontend
npm run dev
```

Open http://localhost:3000

### 7. Default accounts

After seeding, these accounts are available:
- Admin: seed script creates one (check seed_admin.py for credentials)
- Demo user: linked to VNPT-IT company profile

## Project Structure

```
MVP_MoiThau/
├── .env.example              # Environment template
├── docker-compose.yml        # Qdrant + Redis + MinIO
│
├── backend/                  # FastAPI application
│   ├── pyproject.toml
│   ├── alembic/              # DB migrations (5 versions)
│   ├── app/
│   │   ├── main.py           # FastAPI entry point
│   │   ├── config.py         # Settings from .env
│   │   ├── dependencies.py   # DI (auth, DB session)
│   │   ├── core/             # Security, storage, cache, rate limiter, normalize
│   │   ├── models/           # SQLAlchemy models (33 tables)
│   │   ├── schemas/          # Pydantic request/response
│   │   ├── dal/              # Data Access Layer (DB operations)
│   │   ├── services/         # Business logic
│   │   ├── api/v1/           # API endpoints
│   │   │   ├── auth.py       # Register, login, JWT
│   │   │   ├── users.py      # Admin user management
│   │   │   ├── tenders.py    # Tender CRUD + PDF + deactivate/reactivate
│   │   │   ├── companies.py  # Company + capabilities + changelog + reevaluate-all
│   │   │   ├── activities.py # Activity CRUD + upload + complete + cascade reevaluation
│   │   │   ├── analyze.py    # AI pipeline trigger + results + reevaluate
│   │   │   ├── monitoring.py # Cost monitoring dashboard (admin)
│   │   │   ├── ai_tasks.py   # AI task config CRUD
│   │   │   └── agents.py     # LangGraph agent invoke
│   │   ├── agents/           # AI Pipeline (LangGraph)
│   │   │   ├── pipeline/     # Main StateGraph (load→understand→verify→save)
│   │   │   │   ├── graph.py  # Entry point: run_analysis(tender_id)
│   │   │   │   └── state.py  # Pipeline state type
│   │   │   ├── understanding/ # Stage 1 sub-graph (PDF→TOC→requirements)
│   │   │   ├── evidence_matching/ # Stage 2 sub-graph (index→match→win%)
│   │   │   └── shared/
│   │   │       ├── pdf_pipeline.py       # PDF → Markdown (PyMuPDF + VNPT OCR)
│   │   │       ├── toc_extractor.py      # TOC extraction from first 10 pages
│   │   │       ├── requirement_extractor.py  # Full HSMT → structured requirements
│   │   │       ├── capability_indexer.py # Embed company capabilities → Qdrant
│   │   │       ├── rag_indexer.py        # Semantic chunking + embedding
│   │   │       ├── document_preview.py   # Upload preview + AI suggest/validate
│   │   │       ├── reevaluate.py         # Cascade re-evaluation engine
│   │   │       ├── llm_client.py         # Gemini LLM wrapper + cost tracking
│   │   │       ├── vnpt_ocr.py           # VNPT SmartReader OCR client
│   │   │       └── cost_tracker.py       # API call cost/token tracking
│   │   └── scripts/          # Seed scripts
│   ├── data_demo/            # Demo data
│   │   ├── tenders/          # 5 tender JSONs + PDFs
│   │   ├── company/          # VNPT-IT capability JSONs
│   │   └── matching_analysis.json
│   └── tests/                # pytest (18 tests)
│
├── frontend/                 # Next.js application
│   ├── package.json
│   ├── src/
│   │   ├── app/
│   │   │   ├── (auth)/       # Login, Register (animated orbitals)
│   │   │   ├── (dashboard)/  # Main app pages
│   │   │   │   ├── dashboard/    # Overview + KPIs + Win% per tender
│   │   │   │   ├── tenders/      # Tender list + detail
│   │   │   │   │   └── [id]/     # PDF viewer + AI analysis tabs
│   │   │   │   │                 # (Extraction, Matching, Activities)
│   │   │   │   │                 # + deactivate/reactivate
│   │   │   │   ├── company/      # Capabilities (6 tabs) + HSNL changelog
│   │   │   │   ├── portfolio/    # Strategy
│   │   │   │   ├── documents/    # Document workspace
│   │   │   │   ├── results/      # Bid results
│   │   │   │   ├── admin/users/  # User management
│   │   │   │   └── settings/     # 15 config sub-pages
│   │   │   └── layout.tsx
│   │   ├── components/       # shadcn/ui components
│   │   ├── hooks/            # useAuth
│   │   ├── stores/           # Zustand auth store
│   │   └── lib/              # API client, normalize utils
│   └── public/
│
└── demo/                     # Product spec docs
```

## AI Pipeline

When user clicks "Chạy AI phân tích" on a tender:

```
1. PDF → Markdown      (PyMuPDF local, ~2s for 130 pages)
2. TOC Extraction       (LLM reads 10 pages, identifies sections + priorities)
3. Requirement Extract  (LLM reads full HSMT, extracts requirements with source page tracing)
4. Capability Indexing  (Embed company capabilities → Qdrant, runs ONCE per company)
5. Evidence Matching    (For each requirement: query Qdrant → retrieve evidence → LLM evaluate)
6. Win Probability      (LLM estimates based on per-requirement detail)
```

**Cost per tender analysis:** ~$0.006 (40 API calls, 300K tokens, ~120s)

### Re-evaluation Flow

When user completes an activity (bổ sung tài liệu/bằng chứng):

```
Complete activity → Embed evidence → Qdrant
  ├── Re-evaluate specific requirement in current tender
  │   └── Update conclusion + reasoning + clear gap if passed
  ├── Recalculate win probability (with upgrade context)
  └── Cascade: re-evaluate FAILED/INSUFFICIENT in other ANALYZED tenders
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/auth/register | Register (status=waiting) |
| POST | /api/v1/auth/login | Login → JWT token |
| GET | /api/v1/auth/me | Current user profile |
| GET/POST | /api/v1/tenders | List/create tenders |
| GET | /api/v1/tenders/{id} | Tender detail |
| POST | /api/v1/tenders/{id}/upload | Upload HSMT PDF |
| GET | /api/v1/tenders/{id}/pdf | Serve PDF (token auth) |
| POST | /api/v1/tenders/{id}/analyze | Trigger AI analysis |
| GET | /api/v1/tenders/{id}/analysis | Get AI results |
| POST | /api/v1/tenders/{id}/reevaluate | Re-evaluate with current evidence |
| POST | /api/v1/tenders/{id}/deactivate | Bỏ theo dõi kèm lý do |
| POST | /api/v1/tenders/{id}/reactivate | Theo dõi lại |
| GET/POST | /api/v1/tenders/{id}/activities | Activity CRUD |
| GET | /api/v1/tenders/{id}/activities/progress | Progress tracking |
| POST | /api/v1/tenders/{id}/activities/{id}/upload | Upload tài liệu + AI suggest |
| POST | /api/v1/tenders/{id}/activities/{id}/complete | Complete activity (3 modes) |
| POST | /api/v1/tenders/{id}/activities/generate | Auto-generate from gaps |
| GET | /api/v1/companies/{id}/capabilities | Company capabilities (6 groups) |
| GET | /api/v1/companies/{id}/capability-events | HSNL changelog |
| POST | /api/v1/companies/{id}/reevaluate-all | Re-evaluate all ANALYZED tenders |
| GET | /api/v1/monitoring/cost-summary | API cost dashboard (admin) |
| GET/POST | /api/v1/monitoring/llm-provider | Xem/chuyển LLM provider per step |
| POST | /api/v1/monitoring/llm-provider/default | Set default provider |
| DELETE | /api/v1/tenders/{id} | Xóa gói thầu (draft/no_bid only) |
| PATCH | /api/v1/tenders/{id} | Cập nhật thông tin chung |
| GET/POST/PUT/DELETE | /api/v1/ai-tasks | AI task config CRUD |
| GET/POST | /api/v1/users | User management (admin) |

Full OpenAPI docs: http://localhost:8000/docs

## Database Schema (33 tables)

**Core:** users, companies, tenders, tender_documents
**Capabilities:** contracts, personnel, financials, certifications, equipment, partners
**Activities:** tender_activities, capability_events
**AI:** extracted_requirements, evidence_matches, portfolio_selections, what_if_scenarios
**Documents:** bid_documents, document_versions, qa_issues
**Approvals:** approval_gates, approval_decisions
**Config:** categories, data_sources, workflows, required_documents, notification_configs, labor_resources, unit_prices, ai_tasks, roles
**Results:** tender_results, tender_costs, audit_logs

## Tests

```bash
cd backend
uv run pytest tests/ -v  # 18 tests (DB, DAL, API auth)
```

## Demo Data

After running seed scripts:
- **Company:** VNPT Technology (6 contracts, 10 personnel, 3yr financials, 8 certs, 5 partners)
- **Tenders:** 5 IT procurement packages (18.5B-45B VND)
- **PDFs:** Real HSMT documents from gov.vn (vista.gov.vn, mof.gov.vn, mae.gov.vn)
- **AI Tasks:** 5 configurable prompts (scan, extract, match, analyze, explain)

## Environment Variables

See `.env.example` for full list. Required:
- `DATABASE_URL` — PostgreSQL connection (asyncpg)
- `DATABASE_URL_SYNC` — PostgreSQL connection (psycopg2, for background threads)
- `API_KEY` — Gemini API key (extract_requirements cần Gemini context lớn)
- `AZURE_DI_ENDPOINT` + `AZURE_DI_KEY` — Azure embedding API
- `JWT_SECRET_KEY` — JWT signing key

VNPT SmartBot (mặc định cho task nhỏ):
- `SMARTBOT_ACCESS_TOKEN` — VNPT SmartBot access token
- `SMARTBOT_BOT_ID` — Bot ID
- `SMARTBOT_TOKEN_ID` — Token ID (optional)
- `SMARTBOT_TOKEN_KEY` — Token key (optional)

Optional:
- `VNPT_API_KEY` — VNPT SmartReader OCR (for scanned PDFs)
- `LLM_PROVIDER` — Global default: "gemini" or "smartbot"
- `QDRANT_URL` — Qdrant server (default: http://localhost:6333)
- `REDIS_URL` — Redis server (default: redis://localhost:6379)

## Deploy (Docker production)

```bash
# Build
docker build -t bidfusion-backend ./backend
docker build -t bidfusion-frontend ./frontend

# Or use docker-compose with all services
docker compose -f docker-compose.prod.yml up -d
```

## License

Private — VNPT AI Hackathon 2026
