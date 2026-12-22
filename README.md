# Nexora

**Nexora** is a **frontend-first working prototype** of an AI-powered business intelligence and business operating system (AI-BOS) for small and medium-sized enterprises (SMEs), built on **synthetic data only**.

> **Scope update (2026-12-20, Decision `D16`):** This prototype focuses on a complete visual frontend across **13 module/workspace pages** (plus Overview `/` = 14 routes total) with **four fully integrated capabilities** (`NeuroBiz`, `ProfitPilot`, `SupplyIQ`, and `Nexora Pulse`). All other screens use clearly labelled synthetic demonstration data (or concept preview for `Business Digital Twin`). **Nexora AI, LLM integration, RAG, and multi-agent features are excluded from this prototype phase.**
>
> See [docs/PROTOTYPE_ROADMAP.md](docs/PROTOTYPE_ROADMAP.md) (`P01`–`P10`) for the active plan, and [docs/ROADMAP.md](docs/ROADMAP.md) for the preserved long-term full-platform roadmap (including deferred multi-tenant auth/RBAC/RLS milestone `M2`).

> **Important:** This prototype uses **synthetic data only**. It does not connect to real banks, execute real payments, or contact real external business systems.

---

## Current Status: `P10` Complete (Prototype Audit, Demo Guide & Report Evidence Ready)

- **Foundation preserved:** Next.js 15 App Router, TypeScript (strict), Tailwind CSS, FastAPI modular-monolith API (`31` OpenAPI endpoints: `2` health, `8` `/api/v1/finance/*`, `9` `/api/v1/inventory/*`, `4` `/api/v1/neurobiz/*`, `8` `/api/v1/forecasts/*`), PostgreSQL 16 (`pgvector`, Alembic `0002_p09_forecast_runs`, restricted `nexora_app` role), Redis, and Mailpit.
- **Four integrated capabilities (`DONE (VERIFIED)` on backend, DB, API, parity & unit/integration tests):** `ProfitPilot` (`P06`), `SupplyIQ` (`P07`), `NeuroBiz` (`P08`), and `Nexora Pulse` (`P09` — `seasonal_naive` vs `statsmodels_ets`, `scipy==1.14.1` pinned `<1.16`).
- **Nine demo/concept routes + excluded AI:** Sentinel, CustomerIQ, DecisionOS, OrgMind, Connect, Automate, Shield, and Settings carry explicit `SIMULATED` / `Demonstration Only` banners; Business Digital Twin is `FUTURE`; Nexora AI / LLM / RAG / multi-agent remain **excluded** (`D16`; `/nexora-ai` returns `404`).
- **Pending manual items (`NOT VERIFIED` / open):** interactive browser visual review across all 14 routes (Chrome DevTools unavailable in session), `pip-audit` not installed, `npm audit --omit=dev` flags 3 advisories on `next@15.1.6`, `minio/minio` image pull blocked (`D15`), native Windows Postgres on port `5432`, and Git/CI initialization. See [docs/STATUS.md](docs/STATUS.md).

---

## Prototype Module Scope

| Route | Module | Prototype Role | Target Milestone |
|---|---|---|---|
| `/` | Workspace Overview | Live API/DB health & scope summary | `P01–P02` (active) |
| `/neurobiz` | NeuroBiz | **Integrated (`P08`)** — Consolidated live KPIs, charts, drill-down (`fin-defs-v1` + `inv-defs-v1`) | Live `P08` |
| `/profitpilot` | ProfitPilot | **Integrated (`P06`)** — Live FastAPI + PostgreSQL (`fin-defs-v1`, synthetic dataset) | Live `P06` |
| `/supplyiq` | SupplyIQ | **Integrated (`P07`)** — Live FastAPI + PostgreSQL (`inv-defs-v1`, synthetic dataset) | Live `P07` |
| `/pulse` | Nexora Pulse | **Integrated (`P09`)** — Seasonal naive + Statsmodels ETS forecasts & real backtest metrics | Live `P09` |
| `/sentinel` | Nexora Sentinel | `SIMULATED` — Demo UI (local synthetic data) | `P03` |
| `/customeriq` | CustomerIQ | `SIMULATED` — Demo UI (local synthetic data) | `P03` |
| `/decisionos` | DecisionOS | `SIMULATED` — Demo UI (local synthetic data) | `P03` |
| `/orgmind` | OrgMind | `SIMULATED` — Demo UI (local synthetic data) | `P03` |
| `/connect` | Nexora Connect | `SIMULATED` — Demo UI (local synthetic data) | `P03` |
| `/automate` | Nexora Automate | `SIMULATED` — Demo UI (no real outbound actions) | `P03` |
| `/shield` | Nexora Shield | `SIMULATED` — Demo UI (real security deferred to `M2`/`M11`) | `P03` |
| `/digital-twin` | Business Digital Twin | `FUTURE` — Concept preview only | `P03` |
| `/settings` | Workspace Settings | `SIMULATED` — Local prototype preferences UI | `P03` |
| *(excluded)* | Nexora AI / LLM / RAG / Agents | Excluded from this prototype phase | Long-term `ROADMAP.md` |

---

## Repository Layout

```text
nexora/
├── backend/              FastAPI backend skeleton, Alembic config, pytest
├── frontend/             Next.js App Router, TypeScript strict, Tailwind CSS, reusable UI primitives, Vitest
├── infrastructure/       Local Docker helpers (postgres-init.sql with pgvector & nexora_app role)
├── scripts/              Windows PowerShell helper (dev.ps1)
├── docs/                 PROTOTYPE_ROADMAP.md (active), ROADMAP.md (long-term), STATUS.md, DECISIONS.md, etc.
├── .github/workflows/    CI workflow (lint, typecheck, tests, dependency & secret scans)
├── docker-compose.yml    Local multi-service setup (note: MinIO image issue tracked in STATUS.md)
├── .env.example          Dummy environment variable template (copy to .env)
└── AGENTS.md             Operating manual for coding agents
```

---

## How to Run Locally (Beginner Guide)

### Step 1: Create your local `.env` file

```powershell
Copy-Item .env.example .env
```

Never commit `.env` to Git (it is ignored by `.gitignore`).

### Option A: Docker Compose (PostgreSQL + Redis + Mailpit + Backend + Frontend)

Make sure **Docker Desktop** is running.

> **Known upstream issue:** `minio/minio` was removed from Docker Hub, so full `docker-compose up` currently fails on `minio` (tracked as `D15` in `docs/STATUS.md`). Start the 5 working services with:

```powershell
docker-compose -f docker-compose.yml up -d --build postgres redis mailpit backend frontend
docker-compose -f docker-compose.yml ps
```

| Service | URL / Port | Purpose |
|---|---|---|
| Frontend | http://localhost:3000 | Next.js application shell (14 routes) |
| Backend API | http://localhost:8000 | FastAPI (`/health`, `/api/v1/health`, `/docs`) |
| PostgreSQL (`pgvector`) | `localhost:5432` | Relational DB + `vector` + restricted `nexora_app` role |
| Redis | `localhost:6379` | Broker/cache |
| Mailpit | http://localhost:8025 | Local email catcher |
| MinIO (`minio`) | *Pending `D15` image replacement* | Not required by `P01`–`P09` |

### Option B: Run Frontend / Backend Directly (Fast Edit Loop)

**Terminal 1 — Backend (Python 3.11 / 3.12; `backend/.venv` uses CPython 3.11 via `uv`):**

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Frontend (Node.js 20+ / 22+):**

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 — check the top-right status pill and explore all 14 routes in the sidebar.

---

## Synthetic Dataset, Migrations & Seeding (`P05`)

1. **Generate the reproducible synthetic dataset (`bluebird-v1.0.0`, seed `20261031`):**

```powershell
.\backend\.venv\Scripts\python.exe data\synthetic\generator.py --seed 20261031
```

Outputs `data/synthetic/generated/bluebird_v1_dataset.json` and `bluebird_v1_ground_truth.json` (gitignored). See [data/synthetic/README.md](data/synthetic/README.md).

2. **Apply Alembic migrations & seed against Docker PostgreSQL (`nexora-postgres`):**

> **Windows port-5432 note:** If a native Windows PostgreSQL service is already listening on `0.0.0.0:5432`, host commands targeting `localhost:5432` will hit the native service instead of Docker `nexora-postgres`. Run migrations, seeding, and DB integration tests on the `nexora_default` Docker network so they always target `postgres:5432`:

```powershell
docker run --rm --network nexora_default -v "${PWD}:/workspace:ro" -w /workspace/backend `
  -e MIGRATION_DATABASE_URL=postgresql+psycopg://nexora_owner:change-me-local-owner-password@postgres:5432/nexora `
  -e DATABASE_URL=postgresql+psycopg://nexora_app:change-me-local-app-password@postgres:5432/nexora `
  nexora-backend alembic upgrade head

docker run --rm --network nexora_default -v "${PWD}:/workspace:ro" -w /workspace `
  -e DATABASE_URL=postgresql+psycopg://nexora_app:change-me-local-app-password@postgres:5432/nexora `
  -e PYTHONDONTWRITEBYTECODE=1 `
  nexora-backend python backend/scripts/seed_bluebird.py
```

Running `seed_bluebird.py` twice inserts `0` duplicate rows (uses deterministic UUIDs + `ON CONFLICT DO NOTHING` and rebuilds `stock_balances`).

3. **Fresh local demo database reset (requires explicit human approval — destructive):**

Do **not** run on any database with data you want to keep. To wipe and rebuild only the local synthetic Docker volume:

```powershell
docker-compose -f docker-compose.yml down -v
docker-compose -f docker-compose.yml up -d --build postgres redis mailpit backend frontend
# Then re-run the alembic upgrade head and seed_bluebird.py commands above.
```

---

## Developer Commands

| Action | Windows PowerShell | Direct Command |
|---|---|---|
| Generate synthetic dataset | — | `.\backend\.venv\Scripts\python.exe data\synthetic\generator.py --seed 20261031` |
| Run backend checks (local) | — | `.\backend\.venv\Scripts\ruff.exe check backend\app backend\tests backend\scripts data\synthetic\generator.py` / `mypy` / `pytest` |
| Run backend tests (Docker PG) | — | `docker run --rm --network nexora_default -v "${PWD}:/workspace:ro" -w /workspace/backend -e DATABASE_URL=postgresql+psycopg://nexora_app:change-me-local-app-password@postgres:5432/nexora -e PYTHONDONTWRITEBYTECODE=1 nexora-backend pytest -o cache_dir=/tmp/pytest_cache -v` |
| Run frontend checks | — | `npm --prefix frontend run typecheck` / `lint` / `test` / `build` |
| Run frontend audit | — | `npm --prefix frontend audit --omit=dev` |
| Stop Docker stack | `.\scripts\dev.ps1 down` | `docker-compose -f docker-compose.yml down` |

*(See [docs/STATUS.md](docs/STATUS.md) for current verification evidence, known `next@15.1.6` vulnerability warnings, Git setup instructions, and unresolved decisions.)*

---

## Key Documentation

- [docs/PROTOTYPE_ROADMAP.md](docs/PROTOTYPE_ROADMAP.md) — **Active plan (`P01`–`P10`)** for the frontend-first prototype
- [docs/ROADMAP.md](docs/ROADMAP.md) — Long-term full-platform roadmap (`M0`–`M11`, production backlog)
- [docs/STATUS.md](docs/STATUS.md) — Current verified state, checks run, issues, and next action
- [docs/DECISIONS.md](docs/DECISIONS.md) — Decisions (`D1`–`D16`, `H1`–`H6`, open `O-1`–`O-13`)
- [docs/PRODUCT_SCOPE.md](docs/PRODUCT_SCOPE.md) — Original full PRD module scope & role matrix
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Modular monolith & `fin-defs-v1` / `inv-defs-v1` definitions
- [docs/API_CONTRACTS.md](docs/API_CONTRACTS.md) — Backend REST API contract
- [docs/FORECASTING_METHOD.md](docs/FORECASTING_METHOD.md) — `P09` forecasting models, data prep, backtesting & measured Bluebird results
- [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) — Repeatable 13-step walkthrough (5-min & 10-min presentation sequences)
- [docs/REPORT_EVIDENCE.md](docs/REPORT_EVIDENCE.md) — Academic report evidence, tables, scope disclosure & screenshots checklist
