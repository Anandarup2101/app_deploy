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
- API base URL configured in `src/api.js`
  - By default it points to the deployed backend URL:
    - `https://risk-analysis-gtczgeh0gse2f5a5.southindia-01.azurewebsites.net`
  - For local development, switch to `http://localhost:8000` as indicated in comments.

---

## Prerequisites

- For local runtimes:
  - Python 3.11+
  - Node.js 18+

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

> Note: The repo does not include a `.env` file. Use `.env.example` as a template and create one at the appropriate location for your run method (Docker/local).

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

**Important**: Update `frontend/src/api.js`:
- For local backend, uncomment the local baseURL and comment the Azure deployment baseURL.

```js
// baseURL: "http://localhost:8000",
baseURL: "https://risk-analysis-gtczgeh0gse2f5a5.southindia-01.azurewebsites.net",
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
app_deploy/
  README.md
  backend/
    app.py
    Dockerfile
    docker-compose.yml
    requirements.txt
    startup.sh
    models/
    data_cache/
    services/
      inputs/ (xlsx files)
    utils/
  frontend/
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



