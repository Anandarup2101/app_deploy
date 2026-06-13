# Docker Deployment Guide

This guide covers building and running the **Risk Analysis Platform** with Docker. The stack consists of:

| Service  | Image base        | Default port | Description              |
|----------|-------------------|--------------|--------------------------|
| Backend  | `python:3.11-slim`| 8000         | FastAPI + Gunicorn       |
| Frontend | `nginx:alpine`    | 3000         | React production build   |

---

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Docker Compose v2)
- Required data files (not included in git):
  - `backend/models/risk_model_bundle.pkl`
  - `backend/services/inputs/*.xlsx`
- AWS Bedrock API key (for Smart Ask / chat features)

---

## Quick start

### 1. Configure environment variables

Copy the example env file and edit it:

```bash
cp .env.example .env
```

Set at minimum:

```bash
AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-YOUR_TOKEN_HERE
AWS_REGION=us-east-1
```

### 2. Build and run both services

From the **repository root**:

```bash
docker compose up --build
```

### 3. Open the application

| URL | Service |
|-----|---------|
| http://localhost:3000 | Frontend (React UI) |
| http://localhost:8000/health | Backend health check |

---

## Environment variables

Docker Compose reads variables from a `.env` file in the repo root (or from your shell environment).

### Backend (runtime)

Passed to the backend container at **runtime** via `docker-compose.yml`:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AWS_BEARER_TOKEN_BEDROCK` | Yes (for chat) | — | AWS Bedrock bearer token |
| `AWS_REGION` | No | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | No | Claude Haiku 4.5 | Bedrock model identifier |

These are declared in `backend/Dockerfile` with non-secret defaults. The bearer token **must** be supplied when starting the container — never commit it or bake it into the image.

### Frontend (build time)

Passed as a **build argument** when the React image is built:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `REACT_APP_API_URL` | No | `""` (empty) | Backend API base URL |

| `REACT_APP_API_URL` value | When to use |
|---------------------------|-------------|
| *(empty)* | Docker Compose — nginx proxies API calls to the backend container on the same network |
| `http://localhost:8000` | Frontend container talks to backend exposed on the host |
| `https://api.your-domain.com` | Production — frontend and backend hosted on separate domains |

> **Important:** `REACT_APP_API_URL` is embedded into the JavaScript bundle at **build time**. If you change it, rebuild the frontend image:
>
> ```bash
> docker compose build frontend
> ```

### Optional port overrides

| Variable | Default | Description |
|----------|---------|-------------|
| `BACKEND_PORT` | `8000` | Host port mapped to backend container |
| `FRONTEND_PORT` | `3000` | Host port mapped to frontend container |

---

## Deployment scenarios

### Scenario A — Docker Compose (recommended for local / single-server)

Both services run together. API calls from the browser go to the frontend origin; nginx proxies them to the backend.

```bash
# .env
AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-YOUR_TOKEN_HERE
AWS_REGION=us-east-1
REACT_APP_API_URL=
```

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend (direct API access): http://localhost:8000

### Scenario B — Separate backend URL (cloud / split hosting)

Use when the backend is deployed elsewhere (e.g. Azure App Service, ECS, another VM).

```bash
# .env
AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-YOUR_TOKEN_HERE
REACT_APP_API_URL=https://api.your-domain.com
```

```bash
docker compose build frontend
docker compose up -d
```

The React app will call `https://api.your-domain.com` directly. Ensure CORS on the backend allows your frontend origin.

### Scenario C — Backend only

```bash
docker build -t risk-analysis-backend ./backend

docker run -d \
  --name risk-analysis-backend \
  -p 8000:8000 \
  -e AWS_BEARER_TOKEN_BEDROCK="bedrock-api-key-YOUR_TOKEN_HERE" \
  -e AWS_REGION="us-east-1" \
  -v ./backend/models:/app/models:ro \
  -v ./backend/services/inputs:/app/services/inputs:ro \
  -v ./backend/data_cache:/app/data_cache \
  risk-analysis-backend
```

### Scenario D — Frontend only

```bash
docker build \
  --build-arg REACT_APP_API_URL="https://api.your-domain.com" \
  -t risk-analysis-frontend \
  ./frontend

docker run -d \
  --name risk-analysis-frontend \
  -p 3000:80 \
  risk-analysis-frontend
```

---

## Common commands

```bash
# Build images without starting
docker compose build

# Start in background
docker compose up -d --build

# View logs
docker compose logs -f
docker compose logs -f backend
docker compose logs -f frontend

# Stop and remove containers
docker compose down

# Rebuild only the frontend (after changing REACT_APP_API_URL)
docker compose build --no-cache frontend
docker compose up -d frontend

# Rebuild only the backend (after code changes)
docker compose build --no-cache backend
docker compose up -d backend
```

---

## Volume mounts

The backend container mounts these host directories:

| Host path | Container path | Purpose |
|-----------|----------------|---------|
| `backend/models/` | `/app/models` | ML model pickle (read-only) |
| `backend/services/inputs/` | `/app/services/inputs` | Excel input files (read-only) |
| `backend/data_cache/` | `/app/data_cache` | SHAP caches + chat SQLite DB |

Chat history (`chat_history.db`) persists across container restarts as long as `data_cache/` is not deleted.

---

## File reference

```text
risk_analysis-app/
├── .env.example          # Template for root .env (copy to .env)
├── docker-compose.yml    # Orchestrates backend + frontend
├── DOCKER.md             # This file
├── backend/
│   ├── Dockerfile        # Backend image (Bedrock env vars documented)
│   ├── .env.example      # Template for local (non-Docker) development
│   └── ...
└── frontend/
    ├── Dockerfile        # Multi-stage build (REACT_APP_API_URL build arg)
    ├── nginx.conf        # SPA serving + API proxy (docker-compose mode)
    └── src/api.js        # Reads REACT_APP_API_URL at build time
```

---

## Troubleshooting

### Docker daemon not running

```
failed to connect to the docker API ... check if the daemon is running
```

Start Docker Desktop and retry.

### Backend health check fails / container keeps restarting

- Confirm `backend/models/risk_model_bundle.pkl` exists
- Confirm `backend/services/inputs/*.xlsx` files exist
- Check logs: `docker compose logs backend`

### Smart Ask / chat not working

- Verify `AWS_BEARER_TOKEN_BEDROCK` is set in `.env`
- Token must start with `bedrock-api-key-`
- Restart backend after changing env vars: `docker compose up -d backend`

### Frontend cannot reach backend

| Symptom | Fix |
|---------|-----|
| Using docker-compose with empty `REACT_APP_API_URL` | Ensure both containers are running; nginx proxies internally |
| Backend on a different host | Set `REACT_APP_API_URL` to the full backend URL and **rebuild** frontend |
| CORS errors with external backend | Backend allows `*` origins by default; verify backend URL is correct |

### Changes to `REACT_APP_API_URL` not taking effect

React env vars are compiled at build time. Rebuild the frontend image:

```bash
docker compose build --no-cache frontend && docker compose up -d frontend
```

### Port already in use

Change ports in `.env`:

```bash
BACKEND_PORT=8001
FRONTEND_PORT=3001
```

---

## Security notes for GitHub

- **Never commit** `.env` files containing real API keys
- `.env.example` is safe to commit (placeholder values only)
- `AWS_BEARER_TOKEN_BEDROCK` is passed at container runtime, not stored in the image layers
- Add `.env` to `.gitignore` if not already present
