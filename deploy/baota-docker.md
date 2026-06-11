# BaoTa Docker Deployment

This project can be deployed on a BaoTa-managed Linux server with all infrastructure services running in Docker:

- `MySQL`
- `Redis`
- `RabbitMQ`
- `Nginx`
- FastAPI application container
- MQ consumer container

## 1. Server Preparation

Recommended baseline:

- Ubuntu 22.04 LTS or Debian 12
- 2 vCPU / 4 GB RAM minimum
- Docker and Docker Compose available in BaoTa Docker Manager

Open only:

- `22`
- `80`
- `443`

Do not expose `3306`, `6379`, `5672`, or `15672` to the public internet unless there is a specific operational reason.

## 2. Files Used for Deployment

- `Dockerfile`
- `docker-compose.prod.yml`
- `deploy/nginx/default.conf`
- `.env.example`
- `scripts/init_all_tables.py`

## 3. Prepare Production Env File

Copy `.env.example` to `.env` and replace placeholder values:

```bash
cp .env.example .env
```

Required values to update:

- `ASYNC_DATABASE_URL`
- `RABBITMQ_URL`
- `LLM_API_KEY`
- `LLM_BASE_URL`
- `LLM_MODEL`
- `APP_CORS_ORIGINS`

If you keep the default Docker service names, these hostnames should remain:

- `mysql`
- `redis`
- `rabbitmq`

## 4. First Start

Build and start:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Initialize schema:

```bash
docker compose -f docker-compose.prod.yml run --rm app python scripts/init_all_tables.py
```

## 5. Common Commands

View containers:

```bash
docker compose -f docker-compose.prod.yml ps
```

View API logs:

```bash
docker compose -f docker-compose.prod.yml logs -f app
```

View MQ consumer logs:

```bash
docker compose -f docker-compose.prod.yml logs -f mq_consumer
```

Restart all services:

```bash
docker compose -f docker-compose.prod.yml restart
```

Stop all services:

```bash
docker compose -f docker-compose.prod.yml down
```

## 6. Health Checks

After startup, verify:

- `GET /healthz`
- `POST /api/user/login`
- `POST /api/agent/chat`
- `POST /api/agent/chat/stream`

The reverse proxy entry is `nginx`, which forwards traffic to the internal `app` container.

## 7. BaoTa Operation Flow

Recommended flow in BaoTa:

1. Upload the repository to the server.
2. Open BaoTa Docker Manager.
3. Use terminal or compose import to start `docker-compose.prod.yml`.
4. Edit `.env` on the server.
5. Run `python scripts/init_all_tables.py` inside the `app` container.
6. Bind the server domain to the host and point DNS to the server IP.
7. If HTTPS is needed, terminate TLS in BaoTa or extend the Nginx container config with certificates.

## 8. Notes

- `mq_consumer` is a separate long-running container and must stay online.
- `/uploads` is persisted through the `uploads_data` volume.
- The SSE route `/api/agent/chat/stream` already has buffering disabled in Nginx.
- For production, rotate all secrets and do not reuse local development keys.
