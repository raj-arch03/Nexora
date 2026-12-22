# Nexora

**An Evidence-Preserving, Context-Aware Conversational Business Intelligence Platform**

Nexora is a modular business intelligence prototype combining financial analytics, inventory management, machine learning forecasting, and conversational AI.

It integrates business data with Retrieval-Augmented Generation (RAG), local language models, evidence verification, and context-aware conversations.

---

## Overview

Nexora provides a unified workspace for exploring business performance and asking natural-language questions about business information.

The prototype uses **Bluebird Stationers**, a fictional stationery business, as its synthetic dataset.

### Core capabilities

- Business intelligence dashboards
- Financial reporting and analytics
- Inventory management and valuation
- Machine learning forecasting
- Conversational business intelligence
- Document-based RAG
- Hybrid document retrieval
- Evidence-backed AI responses
- Context-aware follow-up questions
- Specialized business component coordination
- Reproducible research evaluation

---

## Architecture

Nexora follows a modular architecture with a separate frontend, backend, database, forecasting layer, and conversational AI layer.

```text
                       NEXORA
                          |
                  Next.js Frontend
                          |
                    FastAPI Backend
                          |
        +-----------------+------------------+
        |                 |                  |
   Business           Forecasting        Nexora AI
   Services            Services          Services
        |                 |                  |
   NeuroBiz           Statsmodels       Context Manager
   ProfitPilot        Seasonal Naive    Query Coordinator
   SupplyIQ           ETS              Hybrid Retrieval
        |                 |             Evidence Verifier
        |                 |                  |
        +-----------------+------------------+
                          |
                   PostgreSQL
                     + pgvector
                          |
                  Local Ollama
                 LLM + Embeddings
```

The conversational layer also communicates directly with Ollama for language generation and embedding requests.

### Architectural principles

- Modular frontend and backend
- Typed API contracts
- Reusable business calculation services
- PostgreSQL-based persistence
- Local language model integration
- Evidence-backed responses
- Deterministic business calculations
- Versioned database migrations
- Reproducible evaluation workflows

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | CSS, shared UI components |
| Visualization | Recharts |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL, pgvector |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Machine Learning | Statsmodels, NumPy, Pandas, SciPy |
| LLM Runtime | Ollama |
| Language Model | Llama 3 (`llama3:latest`) |
| Embedding Model | Qwen3 Embedding (`qwen3-embedding:0.6b`) |
| Document Processing | pdfplumber, text and Markdown extraction |
| Retrieval | pgvector, BM25, Reciprocal Rank Fusion |
| AI Coordination | Typed Python components |
| Testing | Pytest, Vitest |
| Code Quality | Ruff, mypy, ESLint, TypeScript |
| Infrastructure | Docker, Docker Compose |
| Supporting Services | Redis, Mailpit |
| Research | Python evaluation CLI, bootstrap analysis |

---

## Features

### 1. Workspace Overview

The entry point to Nexora.

Features include

- Workspace navigation
- Module access
- Application status
- Integrated business analytics navigation
- Light and dark themes

Route

```text
/
```

### 2. NeuroBiz

Consolidated business intelligence dashboard.

Features include

- Revenue and profitability KPIs
- Financial performance trends
- Inventory health
- Cash movement
- Receivables and payables
- Top-performing products
- Recent business activity
- Reporting period selection
- Drill-down navigation

Route

```text
/neurobiz
```

### 3. ProfitPilot

Financial analytics and reporting.

Features include

- Revenue
- Cost of goods sold
- Gross profit
- Operating expenses
- Net profit before tax
- Cash inflows and outflows
- Period comparisons
- Transaction search
- Transaction details
- Accounts receivable
- Accounts payable
- Historical ageing analysis

Route

```text
/profitpilot
```

### 4. SupplyIQ

Inventory and purchasing analytics.

Features include

- Product catalogue
- Inventory valuation
- Weighted-average costing
- Stock movement history
- Low-stock alerts
- Stockout detection
- Dead-stock classification
- Missing-cost identification
- Purchase order history
- Historical inventory snapshots
- Product-level details

Route

```text
/supplyiq
```

### 5. Nexora Pulse

Machine learning forecasting and model evaluation.

Features include

- Revenue forecasting
- Product demand forecasting
- Seasonal Naive baseline
- Statsmodels ETS forecasting
- Rolling-origin backtesting
- Forecast horizon selection
- Forecast run history
- Prediction intervals
- Model comparison
- MAE
- RMSE
- WAPE
- Interval coverage
- Insufficient-data handling

Route

```text
/pulse
```

### 6. Nexora AI

Evidence-preserving, context-aware conversational business assistant.

Features include

- Natural-language business questions
- Persistent conversations
- Structured business retrieval
- Document RAG
- Hybrid retrieval
- Local LLM generation
- Evidence citations
- Numeric verification
- Date verification
- Context-aware follow-up questions
- Clarification handling
- Specialized business analysts
- Multi-component coordination
- Deterministic fallback responses
- Execution traces
- Research evaluation modes

Route

```text
/nexora-ai
```

---

## Additional Modules

The following modules provide demonstration or concept-level functionality.

| Module | Route | Status |
|---|---|---|
| Nexora Sentinel | `/sentinel` | Demonstration |
| CustomerIQ | `/customeriq` | Demonstration |
| DecisionOS | `/decisionos` | Demonstration |
| OrgMind | `/orgmind` | Demonstration |
| Nexora Connect | `/connect` | Demonstration |
| Nexora Automate | `/automate` | Demonstration |
| Nexora Shield | `/shield` | Demonstration |
| Workspace Settings | `/settings` | Demonstration |
| Business Digital Twin | `/digital-twin` | Future concept |

Demonstration modules provide illustrative interactions. Their functionality should not be interpreted as fully integrated business services.

---

## Machine Learning

Nexora Pulse implements two forecasting approaches.

### Seasonal Naive

A baseline model that predicts a value using the corresponding observation from the previous seasonal cycle.

For monthly data

```text
Forecast(t) = Actual(t - 12)
```

### Statsmodels ETS

An exponential smoothing forecasting approach using Statsmodels.

Depending on the available historical observations, the implementation supports

- Additive error
- Damped trend
- Additive seasonality when sufficient history exists
- Prediction intervals
- Deterministic fallback handling

The current synthetic dataset contains 22 monthly observations, so annual seasonality is disabled for the ETS model in the reported evaluation.

### Forecast evaluation

Models are evaluated through chronological rolling-origin backtesting.

Metrics include

| Metric | Purpose |
|---|---|
| MAE | Mean Absolute Error |
| RMSE | Root Mean Squared Error |
| WAPE | Weighted Absolute Percentage Error |
| Coverage | Empirical prediction-interval coverage |

### Reported revenue forecasting results

| Metric | Seasonal Naive | Statsmodels ETS |
|---|---:|---:|
| MAE | ₹49,771.84 | ₹50,618.07 |
| RMSE | ₹64,287.31 | ₹67,960.60 |
| WAPE | 26.21% | 26.65% |

These results were obtained from synthetic Bluebird Stationers data.

They do not establish real-world forecasting accuracy.

---

## Conversational RAG

Nexora AI combines structured business retrieval with document retrieval.

### Request lifecycle

```text
User Question
      |
Context Resolution
      |
Query Coordinator
      |
+-----------------------------+
| Finance Analyst             |
| Inventory Analyst           |
| Forecast Analyst            |
| Document Analyst            |
| KPI Analyst                 |
+-----------------------------+
      |
Evidence Collection
      |
LLM Answer Generation
      |
Evidence Verification
      |
Answer + Citations
```

### Retrieval technologies

- PostgreSQL
- pgvector
- BM25
- Reciprocal Rank Fusion
- Typed business retrieval tools
- Metadata filtering
- Document chunking

### Language model

```text
llama3:latest
```

The model runs locally through Ollama.

### Embedding model

```text
qwen3-embedding:0.6b
```

Reported embedding dimension

```text
1024
```

### Evidence verification

Nexora AI checks supported claims against retrieved evidence where deterministic verification is possible.

Checks include

- Numeric values
- Currency
- Reporting periods
- Forecast target dates
- Product identifiers
- Missing values
- Document references
- Citation resolution

Responses may include

- Verified answers
- Partially supported answers
- Clarification requests
- Insufficient-evidence responses
- Explicitly labelled deterministic fallbacks

Automated verification has limitations, particularly for semantic support of paraphrased document claims.

---

## Specialized Business Analysts

Nexora AI uses five specialized, read-only business components.

| Component | Responsibility |
|---|---|
| Finance Analyst | Financial metrics and comparisons |
| Inventory Analyst | Stock levels, valuation and inventory status |
| Forecast Analyst | Revenue and product-demand forecasts |
| Document Analyst | Business documents and policy retrieval |
| KPI Analyst | Consolidated business intelligence |

These components are coordinated through typed Python orchestration.

They are not five independently trained LLMs.

---

## Research Evaluation

Nexora evaluates three retrieval configurations.

| Configuration | Description |
|---|---|
| E1_BASIC | Basic single-turn retrieval |
| E2_CONTEXT | Context-aware retrieval |
| E3_COORDINATED | Context-aware retrieval with specialized coordination |

### Benchmark

- Total cases — 60
- Development cases — 18
- Held-out cases — 42
- Live evaluation calls — 126
- Model configuration — Local Ollama Llama 3

### Reported results

| Metric | E1_BASIC | E2_CONTEXT | E3_COORDINATED |
|---|---:|---:|---:|
| Full-system accuracy | 66.67% | 69.05% | 71.43% |
| Model-only accuracy | 64.29% | 66.67% | 69.05% |
| Precision@5 | 66.42% | 70.42% | 72.04% |
| Recall@5 | 82.50% | 83.75% | 86.25% |
| MRR | 0.7562 | 0.8000 | 0.8229 |
| Mean latency | 5.80 s | 5.55 s | 6.11 s |

### Interpretation

The coordinated configuration achieved the highest observed full-system accuracy.

The reported paired bootstrap confidence intervals included zero. Statistically significant superiority has not been established.

The evaluation uses synthetic data, a small held-out benchmark and one live repetition.

---

## Synthetic Dataset

Nexora uses a fictional business called **Bluebird Stationers**.

| Property | Value |
|---|---|
| Dataset | Bluebird Stationers |
| Version | `bluebird-v1.0.0` |
| Seed | `20261031` |
| Historical period | January 2025 – October 2026 |
| Reference date | 31 October 2026 |
| Document corpus | 6 synthetic documents |

The dataset includes

- Products
- Suppliers
- Customers
- Sales
- Expenses
- Financial transactions
- Invoices
- Payments
- Purchase orders
- Stock movements
- Forecast targets
- Business policies
- Supplier agreements

### Example ground-truth values

| Metric | Value |
|---|---:|
| Total revenue | ₹42,15,292.50 |
| COGS | ₹28,71,791.01 |
| Gross profit | ₹13,43,501.49 |
| Operating expenses | ₹12,71,083.70 |
| Net profit before tax | ₹72,417.79 |
| Known inventory valuation | ₹58,717.00 |
| Receivables | ₹73,100.00 |
| Payables | ₹31,600.00 |

Complete inventory valuation remains unavailable where unit costs are missing.

---

## Project Structure

```text
Nexora/
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── Dockerfile
│
├── backend/
│   ├── app/
│   ├── migrations/
│   ├── scripts/
│   ├── tests/
│   ├── requirements.txt
│   ├── pyproject.toml
│   └── Dockerfile
│
├── data/
│   └── synthetic/
│
├── research/
│   ├── benchmark/
│   ├── eval/
│   ├── results/
│   └── tests/
│
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

The exact directory structure may vary with the current repository version.

---

## Getting Started

### Prerequisites

Install the following software.

- Docker Desktop
- Docker Compose
- Ollama
- Git

For local development outside Docker

- Python
- Node.js
- npm

A GPU is helpful for local LLM inference. CPU inference may be slower.

---

## Installation

### Step 1 — Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/Nexora.git
cd Nexora
```

Replace `YOUR_USERNAME` with the GitHub account that owns the repository.

### Step 2 — Configure environment variables

On Windows PowerShell

```powershell
Copy-Item .env.example .env
```

Review the example configuration before starting the application.

Keep local configuration values in `.env`.

### Step 3 — Prepare Ollama

Install Ollama and download the required models.

```powershell
ollama pull llama3:latest
ollama pull qwen3-embedding:0.6b
```

Verify the installed models.

```powershell
ollama list
```

If Ollama is not already running

```powershell
ollama serve
```

Nexora expects the Docker backend to reach the Ollama service running on the host machine.

### Step 4 — Start Docker services

```powershell
docker compose -f docker-compose.yml up -d --build postgres redis mailpit backend frontend
```

Check service status.

```powershell
docker compose -f docker-compose.yml ps
```

### Step 5 — Apply database migrations

Ensure the migration database connection is configured according to the project's environment settings.

```powershell
docker compose exec backend alembic upgrade head
```

If the backend container uses the restricted application database role, provide the configured migration connection through the project's existing migration setup.

### Step 6 — Prepare synthetic data

Generate the Bluebird Stationers dataset using the repository's generator.

```powershell
python data/synthetic/generator.py --seed 20261031
```

Seed the database using the project's seed script and configured database connection.

```powershell
python backend/scripts/seed_bluebird.py
```

For Docker-only environments, run the generator and seed script through the backend container with the required project files mounted.

### Step 7 — Prepare the document corpus

Generate the synthetic Bluebird Stationers documents using the existing corpus generator.

Ingest the generated documents through the document ingestion API.

```text
POST /api/v1/documents/ingest
```

The exact request body is available in the API documentation.

### Step 8 — Open Nexora

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend | http://localhost:8000 |
| API documentation | http://localhost:8000/docs |
| Health endpoint | http://localhost:8000/api/v1/health |
| Nexora AI | http://localhost:3000/nexora-ai |
| Mailpit | http://localhost:8025 |

If the optional object-storage service is unavailable, the core prototype can run using the five services listed above.

---

## Example AI Questions

### Financial analytics

```text
What was our net profit in October 2026?
```

```text
Compare October 2026 revenue with September 2026.
```

### Inventory analytics

```text
Which products are low in stock?
```

```text
What is the inventory value of BB-PEN-001?
```

### Forecasting

```text
Forecast demand for BB-PEN-001 for next month.
```

### Document retrieval

```text
What are the supplier payment terms?
```

```text
What purchasing approvals are required?
```

### Context-aware follow-up

```text
Show low-stock products.
```

Then

```text
Which of those has the highest forecast demand next month?
```

### Multi-module coordination

```text
Which low-stock products have the highest forecast demand in November 2026?
```

### Insufficient evidence

```text
What is the supplier's unrecorded bank account?
```

Nexora AI should acknowledge missing evidence when the requested information is unavailable.

---

## API Overview

| Area | Base path |
|---|---|
| Health | `/api/v1/health` |
| Finance | `/api/v1/finance` |
| Inventory | `/api/v1/inventory` |
| NeuroBiz | `/api/v1/neurobiz` |
| Forecasts | `/api/v1/forecasts` |
| Nexora AI | `/api/v1/ai` |
| Documents | `/api/v1/documents` |

Interactive API documentation

```text
http://localhost:8000/docs
```

OpenAPI schema

```text
http://localhost:8000/openapi.json
```

---

## Testing

### Frontend

```powershell
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
```

### Backend

With the backend development environment configured

```powershell
ruff check backend/app backend/tests
mypy --strict backend/app
pytest backend/tests -v
```

### Docker

```powershell
docker compose -f docker-compose.yml ps
```

```powershell
docker compose logs backend
```

```powershell
docker compose logs frontend
```

### Reported verification

| Check | Result |
|---|---|
| Backend tests | 112 passed |
| Role-gated backend tests | 10 skipped |
| Frontend tests | 35 passed |
| Ruff | Passed |
| Strict mypy | Passed |
| TypeScript | Passed |
| ESLint | Passed |
| AI evaluation metric tests | 4 passed |
| Docker builds | Passed in recorded development runs |

These figures reflect recorded development results. Re-run the checks after making changes.

---

## Research Reproduction

The evaluation framework is located under `research/`.

The held-out benchmark and recorded results are stored in the repository's research directory.

Example command

```powershell
python research/eval/runner.py --split held_out --mode all --run-id ai08_repro_v1
```

The live evaluation requires the configured Nexora services and local Ollama models.

Use a new run ID to preserve previous results.

---

## Current Limitations

- Business data is synthetic.
- Forecasting uses limited historical observations.
- Some products have insufficient forecasting data.
- Some inventory costs are missing.
- Document retrieval uses a small synthetic corpus.
- Conversational context resolution is primarily rule-based.
- LLM outputs can contain formatting errors.
- Verification cannot establish every semantic claim.
- Some responses require deterministic fallback.
- Research evaluation used one live repetition.
- Human semantic entailment ratings were not measured.
- The prototype has not been validated with real business data.
- Some features remain demonstration-only.

---

## Future Improvements

- Larger business datasets
- Longer forecasting histories
- Intermittent-demand forecasting
- Expanded document collections
- Improved semantic evidence evaluation
- Additional language model comparisons
- Repeated research experiments
- Improved conversational context handling
- Additional integrated business modules
- Business Digital Twin implementation
- Broader real-world validation

---

## Useful Commands

### Start services

```powershell
docker compose -f docker-compose.yml up -d --build postgres redis mailpit backend frontend
```

### Check status

```powershell
docker compose -f docker-compose.yml ps
```

### View logs

```powershell
docker compose logs -f backend frontend
```

### Restart frontend

```powershell
docker compose restart frontend
```

### Stop services

```powershell
docker compose -f docker-compose.yml stop
```

---

## Project Status

Nexora is a completed synthetic-data academic prototype with five integrated business and AI modules.

It includes working business analytics, forecasting, conversational retrieval, evidence verification, and a reproducible research evaluation framework.

The remaining modules are clearly identified as demonstrations or future concepts.

---

## Acknowledgements

Nexora uses open-source technologies including Next.js, FastAPI, PostgreSQL, pgvector, SQLAlchemy, Statsmodels, Ollama, and the associated Python and JavaScript ecosystems.

---

## License

A project license has not been specified in this README.

Refer to the repository's `LICENSE` file if one is provided.
