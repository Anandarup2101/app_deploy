# Risk Analysis Platform (Hospital Risk Intelligence)

This repository contains a **FastAPI backend** and a **React frontend** that together provide:

- A hospital risk **dashboard** (cards + multiple charts)
- **Model explainability** outputs (global SHAP + per-hospital waterfall/PDP/trees)
- A **chat/assistant** ("smart ask") that explains dashboard and model outputs using **AWS Bedrock**
- A simple **login** flow backed by `users.xlsx`

---

## Architecture overview

### Backend (`backend/`)
- FastAPI app defined in `app.py`
- Endpoints (high level):
  - `GET /health`
  - `POST /login`
  - `POST /dashboard`
  - `GET /global-shap`
  - `POST /individual-hospital`
  - `POST /charts/geo-heatmap`
  - `POST /charts/cluster-scatter`
  - `POST /llm/ask` (chat with AWS Bedrock)
  - Chat session management:
    - `GET /chat/sessions`
    - `POST /chat/session`
    - `GET /chat/history/{session_id}`
    - `DELETE /chat/session/{session_id}`
  - `POST /llm/waterfall-explanation`
  - `POST /refresh` (clears cached computations)

Backend also loads:
- Predictive model from `models/risk_model_bundle.pkl`
- Precomputed explainability data from `data_cache/*.json`
- Input spreadsheets from `services/inputs/*.xlsx`
- Chat history persisted to SQLite: `data_cache/chat_history.db`

### Frontend (`frontend/`)
- React app defined by `src/`
- API base URL configured in `src/api.js` via the `REACT_APP_API_URL` environment variable
  - Local development (`npm start`): defaults to `http://localhost:8000`
  - Docker Compose: leave `REACT_APP_API_URL` empty — nginx proxies API calls to the backend
  - Separate hosting: set `REACT_APP_API_URL` to your backend URL at image build time

---

## Prerequisites

- For local runtimes:
  - Python 3.11+
  - Node.js 18+
- For Docker deployment:
  - Docker Desktop (or Docker Engine + Compose v2)
  - See **[DOCKER.md](./DOCKER.md)** for full instructions

For chat features:
- **AWS Bedrock** access with API key
- Required environment variables (see below)

---

## Environment variables (AWS Bedrock)

The backend uses AWS Bedrock as the LLM provider. Configuration is defined in `backend/utils/llm.py`.

Set the following environment variables:

- `AWS_BEARER_TOKEN_BEDROCK` - Bearer token from AWS Bedrock Console
- `AWS_REGION` - AWS region (default: `us-east-1`)
- `BEDROCK_MODEL_ID` - Claude model ID (optional, uses Claude Haiku by default)

These are loaded via `python-dotenv` (`load_dotenv()`), so you can place them in a `.env` file.

### Example `.env`

```bash
AWS_BEARER_TOKEN_BEDROCK="bedrock-api-key-YOUR_TOKEN_HERE"
AWS_REGION="us-east-1"
BEDROCK_MODEL_ID="us.anthropic.claude-haiku-4-5-20251001-v1:0"
```

> Note: The repo does not include a `.env` file. Use the templates below and create one for your run method:
> - **Docker (recommended):** copy `.env.example` → `.env` in the **repo root**
> - **Local backend only:** copy `backend/.env.example` → `backend/.env`

---

## Run with Docker (recommended)

The fastest way to run both services together:

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env — set AWS_BEARER_TOKEN_BEDROCK and optionally REACT_APP_API_URL

# 2. Ensure data files exist (see "Data files" section below)

# 3. Build and start
docker compose up --build
```

| URL | Service |
|-----|---------|
| http://localhost:3000 | Frontend |
| http://localhost:8000/health | Backend health check |

### Key environment variables

| Variable | When | Description |
|----------|------|-------------|
| `AWS_BEARER_TOKEN_BEDROCK` | Runtime (backend) | AWS Bedrock API key — **required for chat** |
| `AWS_REGION` | Runtime (backend) | AWS region (default: `us-east-1`) |
| `BEDROCK_MODEL_ID` | Runtime (backend) | Bedrock model ID (optional) |
| `REACT_APP_API_URL` | Build time (frontend) | Backend URL; leave empty for docker-compose nginx proxy |
| `BACKEND_PORT` / `FRONTEND_PORT` | Compose | Host port overrides (optional) |

For deployment scenarios (split hosting, individual images, troubleshooting), see **[DOCKER.md](./DOCKER.md)**.

---

## Data files used by the backend

The backend expects these to exist:

### Model
- `backend/models/risk_model_bundle.pkl`

### Precomputed explainability caches
- `backend/data_cache/shap_summary.json`
- `backend/data_cache/shap_bar.json`
- `backend/data_cache/pdp_data.json`
- `backend/data_cache/waterfall_data.json`
- `backend/data_cache/chat_history.db` (created/updated automatically)

### Spreadsheet inputs
Located in `backend/services/inputs/`:
- `financial_signal.xlsx`
- `operational_change.xlsx`
- `payment_behavior.xlsx`
- `target.xlsx`
- `users.xlsx`

---

## Run frontend locally

From `frontend/`:

```bash
cd frontend
npm install
npm start
```

If npm install fails ou might have to login to npm :

```bash
npm login
```
Then open the URL shown by `npm start` (typically `http://localhost:3000`).

The API base URL defaults to `http://localhost:8000` in `src/api.js`. To point at a different backend during local dev:

```bash
# Windows (PowerShell)
$env:REACT_APP_API_URL="https://api.your-domain.com"; npm start

# Linux / macOS
REACT_APP_API_URL=https://api.your-domain.com npm start
```

---

## Run backend locally

### 1) Create a Python virtual environment
From `backend/`:

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 2) Install dependencies
```bash
pip install -r requirements.txt
```

### 3) Start the server
```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Or use Gunicorn + Uvicorn worker (matches `startup.sh`):

```bash
./startup.sh
```

---

## API quick reference (what the frontend calls)

- **Login**
  - `POST /login`
  - Body: `{ "username": "...", "password": "..." }`

- **Dashboard**
  - `POST /dashboard`
  - Body matches `DashboardFilters`:
    - `location: { min_lat, max_lat, min_lon, max_lon }`
    - `specialty: ["..."]`
    - `risk_tier: ["Low","Medium","High","Critical"]`
    - `exposure_range: { min, max }`

- **Global SHAP**
  - `GET /global-shap`

- **Individual hospital context**
  - `POST /individual-hospital`
  - Body: `{ "hospital_name": "..." }`

- **Charts**
  - `POST /charts/geo-heatmap`
  - `POST /charts/cluster-scatter`

- **Smart Ask / Chat**
  - `POST /llm/ask`
  - Body: `{ "prompt": "...", "session_id": "..." }` (session_id optional)

- **Chat sessions**
  - `GET /chat/sessions`
  - `POST /chat/session`
  - `GET /chat/history/{session_id}`
  - `DELETE /chat/session/{session_id}`

---

## Notes on caching and refresh

The backend caches expensive computations using `functools.lru_cache` (see `utils/data_utils.py`).

To clear cached dashboard/explainability computations:

- `POST /refresh`

---

## Notes on chat history storage

- Stored as SQLite DB: `backend/data_cache/chat_history.db`
- Sessions are limited to **7** total using FIFO eviction (oldest deleted).

Because the DB is inside the backend folder, it persists as long as that directory is not wiped.

---

## Project structure (key folders)

```text
risk_analysis-app/
  README.md
  DOCKER.md              # Docker deployment guide
  docker-compose.yml     # Run both services
  .env.example           # Docker env template (copy to .env)
  backend/
    app.py
    Dockerfile
    requirements.txt
    startup.sh
    models/
    data_cache/
    services/
      inputs/ (xlsx files)
    utils/
  frontend/
    Dockerfile
    nginx.conf
    package.json
    src/
      api.js
      components/
      pages/
```

---

## Troubleshooting

### Backend fails at startup (model/features mismatch)
`services/prediction.py` validates that all model features exist in the loaded dataframe.
If you changed input spreadsheets, ensure they contain all columns listed in the pickle bundle.

### Smart Ask returns errors / LLM not working
Most common cause: missing AWS Bedrock environment variables.
Verify:
- `AWS_BEARER_TOKEN_BEDROCK` is set and starts with `bedrock-api-key-`
- `AWS_REGION` is correct (e.g., `us-east-1`)
- AWS Bedrock API is accessible from your network
- Check logs for detailed error messages from the Bedrock provider

### CORS / frontend can’t reach backend
CORS in backend is permissive (`allow_origins=["*"]`), but if you harden it later, set allowed origins to your frontend domain.

---



