# FieldLink

**Intelligent Data Capture & Schedule-Linking Layer for Infrastructure Project Management**

FieldLink takes messy daily site updates (free text, quantity, optional photo), extracts structured fields, links each update to the right baseline schedule activity with confidence scoring and a human review queue, and computes real-time planned vs. actual progress, S-curves, Gantt overlays, delay alerts, and finish-date forecasts.

## Architecture

- **Framework:** Django 5.2 LTS + Server-rendered templates + HTMX + Tailwind CSS + Chart.js + `frappe-gantt`
- **Apps:**
  - `apps/schedule`: `Project`, `WBSNode`, `Activity`, `Dependency`, CSV/MS Project XML importers (with `networkx` cycle rejection), and `seed_demo`.
  - `apps/capture`: `ProgressEntry`, mobile-friendly capture form, HTMX-filtered entry list & review queue.
  - `apps/linking`: `LinkCandidate`, pure-Python chainage parser (`chainage.py`), LLM + regex fallback extractor (`extraction.py`), TF-IDF + `rapidfuzz` scorer (`scoring.py`), transaction-safe linking service (`service.py`), and `evaluate_linking`.
  - `apps/analytics`: Pure-Python progress, S-curve, delay flag, productivity forecast, and topological delay propagation (`progress.py`, `forecast.py`), plus dashboard & JSON/HTMX endpoints.

## Quick Start

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Apply migrations and seed the 8 km water pipeline demo
python manage.py migrate
python manage.py seed_demo

# 4. Run the development server
python manage.py runserver
```

Open `http://127.0.0.1:8000/` for the control-tower dashboard, `http://127.0.0.1:8000/entries/new/` for mobile-friendly site capture, and `http://127.0.0.1:8000/entries/` for the review queue.

## Key Commands

```powershell
python manage.py seed_demo                 # Load synthetic 8 km pipeline + demo entries
python manage.py evaluate_linking          # Run ablation evaluation on labelled_updates.json
python manage.py simulate_day              # Inject a live batch of daily site updates
python manage.py import_schedule <csv/xml> # Import custom schedule (+ optional --deps)
pytest                                     # Run unit & integration test suite
ruff check .                               # Run linter
```

## Roles & Demo Accounts (`seed_demo`)

Operational routes enforce `@login_required` and Django Group role checks (`/accounts/login/`):

| Username | Password | Role | Permissions |
|---|---|---|---|
| `site_engineer` | `fieldlink123` | Site Engineer | Submit field updates & DPR photos, browse projects/activities |
| `planner` | `fieldlink123` | Planner | Capture + confirm/reject review links, import schedules, simulate day |
| `admin` | `admin123` | Project Manager (Superuser) | Full access + Django Admin |

The quick-login buttons are shown only when demo-account access is enabled. The Render Blueprint enables the public `site_engineer` and `planner` demo accounts with `fieldlink123`; they use synthetic demo data. The production `admin` superuser remains protected by its generated Render password and is not included as a quick-login button.

## Configuration

Copy `.env.example` to `.env` to override defaults (`DATABASE_URL` for PostgreSQL, `LLM_API_KEY` for optional OpenAI-compatible JSON extraction + Vision OCR with automatic regex/`pytesseract` fallback, `USE_EMBEDDINGS=True` for optional `sentence-transformers` scoring, or delay/linking thresholds).

## Deploy to Render

The repository includes a Render Blueprint (`render.yaml`) for a free web service and PostgreSQL database in Singapore. To deploy:

1. In the [Render Dashboard](https://dashboard.render.com/blueprints), create a Blueprint Instance and connect `kusuma1166/fieldlink`.
2. Apply the Blueprint. It builds static files, runs migrations, seeds the demo project, and creates the `admin` superuser with a generated password.
3. In the Render service's environment settings, reveal `DJANGO_SUPERUSER_PASSWORD` to sign in at `/accounts/login/`.

Render's free PostgreSQL databases expire after 30 days, and free web services may sleep when idle. Upgrade the database for persistent long-term use; uploaded media also requires persistent storage.
