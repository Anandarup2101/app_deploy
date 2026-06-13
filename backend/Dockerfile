FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# AWS Bedrock — override at runtime via docker-compose or `docker run -e`
# Never bake AWS_BEARER_TOKEN_BEDROCK into the image; pass it when starting the container.
ENV AWS_BEARER_TOKEN_BEDROCK=
ENV AWS_REGION=us-east-1
ENV BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

CMD ["gunicorn", "-w", "2", "-k", "uvicorn.workers.UvicornWorker", "app:app", "--bind", "0.0.0.0:8000", "--timeout", "120"]
