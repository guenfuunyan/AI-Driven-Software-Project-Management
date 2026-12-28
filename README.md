# AI-Driven Software Project Management

Hệ thống quản lý dự án phần mềm theo Agile/Scrum, tích hợp các AI Agent để phân tích yêu cầu, phân rã công việc, ước lượng Story Point, đánh giá rủi ro, dự báo Sprint và hỗ trợ phân công. Dự án hỗ trợ chế độ Mock mặc định nên có thể chạy và kiểm thử mà không cần khóa API.

## Trạng thái hiện tại

MVP và các luồng nâng cao đã được triển khai trong mã nguồn:

- Đăng nhập JWT, refresh token, hồ sơ người dùng và phân quyền RBAC
- Quản lý dự án, thành viên, Epic, Feature và Release
- Quản lý Sprint, User Story, Task và lịch sử thay đổi Task
- Dashboard KPI, Burndown Chart và Velocity
- Quản lý rủi ro, bình luận, thông báo và báo cáo
- Các AI Agent: Requirement, Planning, Task, Risk, Forecast, Assignment, Review và Documentation
- Multi-agent deliberation, Agent-to-Agent pipeline, SSE streaming và HITL resolution
- Autonomous PM: delay monitor, change request, RAG tìm ngữ cảnh, workflow checkpoint và resume
- Local AI Hub: Ollama, OpenAI-compatible provider, Mock provider, model profile và role pack
- Giao thức hành động AI: execute và rollback; theo dõi AI Job, PromptHistory và AIUsage
- Giao diện React với kiểm tra phạm vi truy cập theo vai trò
- Ứng dụng Electron Desktop chạy FastAPI sidecar và SQLite cục bộ
- Portable Agent Workflow CLI có thể xuất báo cáo Markdown/JSON và HTML dashboard
- Docker Compose cho PostgreSQL, Redis, AI Service, Spring Gateway và Frontend

Các hạng mục trong tài liệu khái niệm không có nghĩa là đã được triển khai hoàn toàn. Redis và Spring Gateway hiện có trong Docker Compose/gateway, trong khi luồng dữ liệu nghiệp vụ chính của ứng dụng đang được xử lý bởi AI Service FastAPI.

## Kiến trúc

```mermaid
flowchart LR
    Browser["Trình duyệt"] -->|REST /api| Frontend["React + Vite"]
    Frontend -->|Development proxy| AI["FastAPI AI Service :8000"]
    Frontend -->|Docker/Nginx proxy| Gateway["Spring Boot Gateway :8080"]
    Gateway -->|Proxy REST| AI
    Desktop["Electron Desktop"] --> Frontend
    Desktop -->|Python sidecar| AI
    CLI["Portable Agent Workflow CLI"] -->|Dùng chung agent runtime| AI
    AI -->|SQLModel| DB[("SQLite local / PostgreSQL")]
    AI -->|Mock hoặc LLM| Providers["Ollama / OpenAI-compatible / OpenAI"]
    Redis["Redis :6379"]
```

Trong môi trường phát triển web, Vite proxy `/api` trực tiếp sang AI Service. Trong Docker Compose, Nginx proxy `/api` sang Spring Gateway, sau đó Gateway chuyển tiếp sang AI Service. Ứng dụng Electron mở cùng frontend và tự khởi chạy AI Service sidecar trên loopback; CLI portable gọi trực tiếp agent runtime của AI Service, không cần giao diện web.

## Công nghệ

| Thành phần | Công nghệ chính |
|---|---|
| Frontend | React 18, TypeScript, Vite 6, Ant Design, Recharts, Zustand |
| Desktop | Electron 33, TypeScript, electron-builder |
| AI Service | Python 3.10+, FastAPI, SQLModel, Pydantic, OpenAI SDK, HTTPX |
| API Gateway | Java 21, Spring Boot 3.2.4, Spring Data JPA, Maven |
| Cơ sở dữ liệu | SQLite cho chạy local, PostgreSQL 16 cho Docker |
| AI runtime | Mock, Ollama local, OpenAI-compatible API và OpenAI |
| Triển khai | Docker Compose, Nginx |

Lưu ý: các phiên bản cài đặt cụ thể được quản lý trong `frontend/package.json`, `ai-service/requirements.txt` và `backend/pom.xml`.

## Giao diện

Các trang frontend hiện có:

- Dashboard
- Dự án
- Sprint Kanban
- Yêu cầu/User Stories
- Công việc/Tasks
- Rủi ro
- Dự báo
- Trợ lý AI
- Autonomous PM
- Local AI Hub
- Báo cáo
- Cài đặt

## Electron Desktop

Ứng dụng desktop dùng lại frontend React và AI Service. Electron khởi chạy FastAPI sidecar trên `127.0.0.1`, tự chọn cổng trống nếu cổng mặc định đang bận, và lưu SQLite trong thư mục dữ liệu riêng của ứng dụng. Sidecar được dừng khi đóng app. Các model Ollama/LM Studio không được đóng gói cùng bộ cài.

Chạy ở chế độ phát triển:

```bash
cd frontend
npm install

cd ../desktop
npm install
npm run dev
```

Đóng gói bộ cài Windows:

```bash
cd desktop
npm run dist:win
```

Trong Local AI Hub, có thể cấu hình Ollama hoặc OpenAI-compatible provider. Mock/fallback được bật mặc định để ứng dụng vẫn chạy khi chưa có model local.

## Portable Agent Workflow CLI

Script CLI tái sử dụng agent runtime và orchestration của AI Service để chạy workflow đa Agent ngoài giao diện web, gồm phân tích User Story, ước lượng Story Point, phân rã Task, rà soát rủi ro và deliberation. Có thể chạy tương tác hoặc xuất báo cáo Markdown/JSON và HTML:

```bash
# Sau khi cài dependencies Python của ai-service
python scripts/portable_agent_workflow.py --interactive
python scripts/portable_agent_workflow.py --project-id 1 --story "Tích hợp cổng thanh toán"
python scripts/portable_agent_workflow.py --export workflow-report.md --html workflow-dashboard.html
```

Có thể dùng launcher tương tác `scripts/run_workflow.sh` (Linux/macOS) hoặc `scripts/run_workflow.bat` (Windows). Mặc định các action cần phê duyệt không tự động được thực thi; chỉ bật `--auto-execute` khi chủ động muốn áp dụng action vào database.

## AI Agents và API

| Agent | Endpoint | Chức năng |
|---|---|---|
| Requirement | `POST /ai/analyze` | Phân tích yêu cầu và gợi ý Acceptance Criteria |
| Planning | `POST /ai/story-point` | Ước lượng Fibonacci Story Point |
| Task | `POST /ai/breakdown` | Phân rã User Story thành Task |
| Risk | `POST /ai/risk` | Phát hiện rủi ro và đề xuất mitigation |
| Forecast | `POST /ai/forecast` | Dự báo tiến độ và lưu kết quả forecast |
| Assignment | `POST /ai/assign` | Gợi ý và áp dụng phân công Task |
| Review | `POST /ai/review` | Rà soát nội dung |
| Documentation | `POST /ai/documentation` | Sinh tài liệu theo chủ đề |

Các endpoint đa Agent bổ sung:

- `POST /ai/deliberate` và `POST /ai/deliberate/stream`
- `POST /ai/pipeline/run`
- `GET /ai/deliberations`
- `GET /ai/actions`
- `POST /ai/actions/{action_id}/execute`
- `POST /ai/actions/{action_id}/rollback`
- `POST /autonomous-pm/monitor/run`
- `POST /autonomous-pm/change-requests`
- `GET /autonomous-pm/workflows`
- `POST /autonomous-pm/workflows/{run_id}/resume`
- `GET /local-ai/status`

API đầy đủ có tại `http://localhost:8000/docs` khi AI Service đang chạy.

## Phân quyền

| Role | Quyền truy cập chính |
|---|---|
| `admin` | Quản trị hệ thống, AI, dự án và nhật ký |
| `pm` | Quản lý dự án, Sprint, AI và phê duyệt |
| `developer` | Xem dự án được phân công, cập nhật Task và chạy công cụ AI |
| `viewer` | Chỉ xem dashboard, dự án, sprint, báo cáo và dữ liệu |

## Tài khoản demo

Tài khoản được tạo tự động bởi `ai-service/app/seed.py`:

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | admin |
| `pm` | `pm123456` | pm |
| `dev` | `dev123456` | developer |
| `viewer` | `viewer123456` | viewer |

Các tài khoản demo chỉ phù hợp cho môi trường phát triển.

## Chạy local

### 1. AI Service

Linux/macOS:

```bash
cd ai-service
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

Windows PowerShell:

```powershell
cd ai-service
py -3 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

AI Service mặc định dùng SQLite `dev.db`, tự khởi tạo bảng và seed dữ liệu ở startup. Chế độ Mock mặc định được bật với `AI_USE_MOCK=true`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Mở `http://localhost:5173`.

### 3. Spring Gateway

Chỉ cần khi kiểm thử gateway riêng:

```bash
cd backend
mvn spring-boot:run
```

Gateway chạy tại `http://localhost:8080`. Cấu hình endpoint AI mặc định cần khớp với AI Service đang chạy.

## Chạy bằng Docker Compose

```bash
docker compose up --build
```

Sau khi khởi động:

- Frontend: `http://localhost:5173`
- Spring Gateway: `http://localhost:8080`
- AI Service: `http://localhost:8000`
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

Dừng và xóa container:

```bash
docker compose down
```

Để xóa cả dữ liệu PostgreSQL:

```bash
docker compose down -v
```

## Cấu hình AI

Mặc định:

```env
AI_USE_MOCK=true
AI_FALLBACK_TO_MOCK=true
DEFAULT_LLM_PROVIDER=ollama-local
OLLAMA_BASE_URL=http://127.0.0.1:11434
OPENAI_COMPAT_BASE_URL=http://127.0.0.1:1234/v1
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
```

Để dùng OpenAI trực tiếp, cấu hình `AI_USE_MOCK=false` và khóa API trong biến môi trường. Không commit khóa API vào Git.

Mock mode vẫn ghi nhận PromptHistory và AIUsage thông qua luồng AI Service, nên dashboard và nhật ký AI có thể kiểm thử độc lập.

## Kiểm thử

AI Service:

```bash
cd ai-service
pytest tests/ -q
```

Frontend:

```bash
cd frontend
npm test
npm run build
```

Spring backend:

```bash
cd backend
mvn test
```

## Cấu trúc thư mục

```text
AI-Driven-Software-Project-Management/
├── ai-service/
│   ├── app/
│   │   ├── api/             # REST routers
│   │   ├── core/            # JWT và RBAC
│   │   ├── prompts/         # Prompt library
│   │   ├── services/        # AI, orchestration, RAG, ML và workflow
│   │   ├── models.py        # SQLModel schemas
│   │   ├── seed.py          # Dữ liệu demo
│   │   └── main.py          # FastAPI application
│   └── tests/
├── frontend/
│   └── src/
│       ├── api/
│       ├── components/
│       ├── pages/
│       ├── store/
│       └── utils/
├── desktop/                # Electron shell, preload và Python sidecar
├── scripts/                # Portable Agent Workflow CLI và launchers
├── backend/
│   └── src/main/java/com/aipm/
├── graphify-out/            # Graphify code map/report được sinh tự động
├── docker-compose.yml
└── README.md
```

## Graphify Code Map

`graphify-out/GRAPH_REPORT.md` là ảnh chụp đồ thị phụ thuộc mã nguồn được tạo tự động, hữu ích để định hướng giữa các module nhưng không thay thế việc đọc code. Báo cáo ngày 2026-12-27 ghi nhận 1.212 nodes, 3.317 edges và 63 communities; các hub nổi bật gồm frontend API client, SQLModel entities, AI Service entry point, orchestration, agent bus, RAG, Electron Desktop và portable workflow.

Đồ thị này chưa bao phủ toàn repository: báo cáo chỉ phân tích 120 file và cảnh báo 111/257 file không có extractor được hỗ trợ (phần lớn là `.jar`, `.license`, `.puml`). Một phần quan hệ cũng là suy luận, vì vậy hãy xác minh trong mã nguồn trước khi dựa vào chúng. Sau khi thay đổi code, cập nhật bản đồ bằng `graphify update .`.

## Lưu ý an toàn

- Không commit `.env`, khóa API hoặc secret
- Các workflow HITL nên được phê duyệt thủ công trước khi execute
- Các hành động AI đã execute có thể dùng rollback khi action record hỗ trợ snapshot
- Redis chưa bắt buộc cho luồng chạy local mặc định

## Đóng góp

Mọi thay đổi nên đi kèm kiểm thử phù hợp và cập nhật tài liệu API/client khi thay đổi contract.
