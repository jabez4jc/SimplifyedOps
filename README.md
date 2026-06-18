# SimplifyedOps

A production-ready multi-cloud server operations and cost-optimization dashboard for managing instances across **AWS EC2**, **Amazon Lightsail**, **GCP Compute Engine**, **Azure VMs**, and **Linode** from one interface.

---

## Architecture

```
SimplifyedOps/
├── backend/                  # FastAPI + PostgreSQL + Redis + Celery
│   ├── app/
│   │   ├── api/v1/           # REST endpoints (auth, servers, schedules, costs, credentials, audit)
│   │   ├── core/             # Config, database, security, logging
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── providers/        # Cloud provider adapters (AWS EC2, GCP, Azure, Linode)
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   └── workers/          # Celery tasks (sync, schedules, idle monitor, cost analysis)
│   ├── migrations/           # Alembic database migrations
│   └── tests/                # pytest test suite
├── frontend/                 # Next.js 14 + TypeScript + Tailwind CSS
│   └── src/
│       ├── app/              # App Router pages (dashboard, servers, costs, schedules, audit, settings)
│       ├── components/       # Reusable UI components
│       ├── lib/              # API client, Zustand store, utilities
│       └── types/            # TypeScript domain types
├── infra/
│   ├── nginx/                # Reverse proxy configuration
│   └── postgres/             # DB initialization
├── docker-compose.yml        # Development stack
├── docker-compose.prod.yml   # Production stack
└── .github/workflows/ci.yml  # CI pipeline
```

---

## Quick Start (Docker)

### 1. Clone and configure

```bash
cp .env.example .env
```

Edit `.env` — at minimum set:
```bash
SECRET_KEY=<generate: python -c "import secrets; print(secrets.token_urlsafe(32))">
POSTGRES_PASSWORD=<strong-password>
```

### 2. Start the stack

```bash
docker compose up -d
```

| Service | Port | Description |
|---------|------|-------------|
| Frontend | 3000 | Next.js dashboard |
| Backend API | 8000 | FastAPI + Swagger docs at `/api/docs` |
| Flower | 5555 | Celery task monitor |
| PostgreSQL | 5432 | Primary database |
| Redis | 6379 | Cache + message broker |

### 3. Run database migrations

```bash
docker compose exec backend alembic upgrade head
```

### 4. Create the first admin user

```bash
docker compose exec backend python -c "
import asyncio
from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.core.security import get_password_hash

async def create():
    async with AsyncSessionLocal() as db:
        user = User(
            email='admin@yourcompany.com',
            username='admin',
            hashed_password=get_password_hash('changeme'),
            is_superuser=True,
        )
        db.add(user)
        await db.commit()
        print('Admin user created')

asyncio.run(create())
"
```

### 5. Open the dashboard

Visit **http://localhost:3000** and sign in.

---

## Local Development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d postgres redis
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Separate terminals:
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

### Frontend

```bash
cd frontend
npm install --legacy-peer-deps
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev
```

### Tests

```bash
cd backend && pytest tests/ -v
```

---

## Adding a Cloud Account

Go to **Settings → Add Cloud Account** and provide credentials:

| Provider | Required Fields |
|----------|----------------|
| AWS EC2 / Lightsail | Access Key ID, Secret Access Key |
| GCP | Project ID, Service Account Key JSON |
| Azure | Tenant ID, Client ID, Client Secret, Subscription ID |
| Linode | API Token |

Server sync runs every 5 minutes (configurable via `SERVER_SYNC_INTERVAL`).

---

## Features

| Feature | Details |
|---------|---------|
| **Unified Inventory** | Provider, region, status, IP, CPU/RAM/disk, tags, environment, owner, hourly + monthly cost |
| **Server Actions** | Start / stop / restart; bulk actions up to 50 servers; protected-server guard |
| **Safe Shutdown** | Policies: none, drain, wait_for_jobs, block; configurable drain timeout |
| **Schedules** | Reusable start/stop/restart schedules; timezone, weekday/weekend/holiday support; temporary overrides with auto-expiry; idempotent execution |
| **Idle Shutdown** | CPU + network threshold detection; configurable idle duration before auto-stop |
| **Post-Start Health** | HTTP, TCP, and agent heartbeat checks after server start |
| **Cost Analytics** | MTD spend, 30-day forecast, daily trend chart, provider breakdown, idle cost, potential savings |
| **Rightsizing** | 14-day utilization analysis → downsize recommendations with savings estimates |
| **Cost Anomalies** | Spike detection with expected vs actual comparison |
| **Budget Alerts** | Per-provider or global monthly budget with configurable threshold |
| **Audit Log** | Immutable record of every action with user, IP, before/after state |
| **RBAC** | Roles: super_admin, admin, operator, viewer |
| **Credential Security** | Fernet encryption for all stored cloud credentials |
| **Background Jobs** | Idempotent Celery tasks with retry, concurrency limits, and execution state tracking |

---

## Environment Variables

See [`.env.example`](.env.example) for the full reference.

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | JWT signing key | **Required** |
| `DATABASE_URL` | Async PostgreSQL URL | **Required** |
| `REDIS_URL` | Redis connection URL | **Required** |
| `CREDENTIAL_ENCRYPTION_KEY` | Fernet key for credential encryption | Derived from SECRET_KEY |
| `SERVER_SYNC_INTERVAL` | Seconds between server syncs | `300` |
| `CPU_IDLE_THRESHOLD` | CPU % below which a server is considered idle | `5.0` |
| `IDLE_DURATION_MINUTES` | Minutes idle before auto-stop triggers | `60` |

---

## Production Deployment

```bash
cp .env.example .env.production
# Edit .env.production with production secrets

docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

Production stack adds: Nginx reverse proxy with rate limiting, Redis auth, 2× Celery worker replicas.

---

## API Documentation

- **Swagger UI**: http://localhost:8000/api/docs
- **ReDoc**: http://localhost:8000/api/redoc
- **OpenAPI JSON**: http://localhost:8000/api/openapi.json
