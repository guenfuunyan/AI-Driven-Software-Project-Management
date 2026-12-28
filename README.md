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
- Docker Compose cho PostgreSQL, Redis, AI Service, Spring Gateway và Frontend

Các hạng mục trong tài liệu khái niệm không có nghĩa là đã được triển khai hoàn toàn. Redis và Spring Gateway hiện có trong Docker Compose/gateway, trong khi luồng dữ liệu nghiệp vụ chính của ứng dụng đang được xử lý bởi AI Service FastAPI.

## Kiến trúc

```mermaid
flowchart LR
    Browser["Trình duyệt"] -->|REST /api| Frontend["React + Vite"]
    Frontend -->|Development proxy| AI["FastAPI AI Service :8000"]
    Frontend -->|Docker/Nginx proxy| Gateway["Spring Boot Gateway :8080"]
    Gateway -->|Proxy REST| AI
    AI -->|SQLModel| DB[("SQLite local / PostgreSQL")]
    AI -->|Mock hoặc LLM| Providers["Ollama / OpenAI-compatible / OpenAI"]
    Redis["Redis :6379"]
```

Trong môi trường phát triển, Vite proxy `/api` trực tiếp sang AI Service. Trong Docker Compose, Nginx proxy `/api` sang Spring Gateway, sau đó Gateway chuyển tiếp sang AI Service.

## Công nghệ

| Thành phần | Công nghệ chính |
|---|---|
| Frontend | React 18, TypeScript, Vite 6, Ant Design, Recharts, Zustand |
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
├── backend/
│   └── src/main/java/com/aipm/
├── docker-compose.yml
└── README.md
```

## Lưu ý an toàn

- Không commit `.env`, khóa API hoặc secret
- Các workflow HITL nên được phê duyệt thủ công trước khi execute
- Các hành động AI đã execute có thể dùng rollback khi action record hỗ trợ snapshot
- Redis chưa bắt buộc cho luồng chạy local mặc định

## Đóng góp

Mọi thay đổi nên đi kèm kiểm thử phù hợp và cập nhật tài liệu API/client khi thay đổi contract.
