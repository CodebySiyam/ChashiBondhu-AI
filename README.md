# ChashiBondhu AI

A climate-aware, demand-linked agricultural decision-support platform for farmers across Bangladesh (8 divisions, 64 districts, upazila-level locations).

Climate-aware agricultural platform for Bangladeshi farmers: verified crop-suitability guidance, pre-harvest buyer matching, direct marketplace without middlemen, and a grounded Bangla farming assistant. Built with FastAPI, Supabase and NASA POWER data.

> **Competition:** International AI Builders Congress. 
>
> **Domain:** AgriSphere AI. 
>
> **Challenge:** FarmMarket (fair-price market access and demand matching).
>
> **Live demo:**  https://chashibondhu-ai-5y1e.onrender.com
>
> **Demo video:** https://youtu.be/gBoiKEE6Q7s?si=BwNOzzv6k2BC3EBj

---

## The problem

Farmers struggle to choose crops under changing climate and to find fair, reliable buyers. Limited local climate insight, uncertain demand, price-information gaps and dependence on intermediaries lead to poor planting decisions, weak bargaining power and unsold produce.

## Our approach

Connect **what a farmer can grow** with **what buyers want**.

- **Verified, explainable advice.** Every suitability result shows the value, the requirement, the source and the data type. Monthly estimates are labelled and are not daily weather forecasts.
- **Honest AI.** Assistants answer only from retrieved, cited material. When data is missing the system says "unknown" instead of guessing, and it never prescribes doses, fertilizers or pesticides.
- **Built for Bangladesh.** Bangla and English interface, Banglish search for places, local land units (bigha, kani, decimal) and offline drafts for weak connections.
- **Interest is not an order.** Buyer matches are potential opportunities until the buyer confirms.

---

## Features

### Crop planning
- **Suitability engine** (`src/chashibondhu/crop_planning/`): a rule engine that checks temperature, soil pH, season and BARC upazila-level crop zoning. It returns *suitable*, *marginal*, *not suitable* or *unknown*, with the evidence for each factor.
- Local expert zoning (BARC) takes priority over global estimates (SoilGrids). Market demand is deliberately kept out of the suitability verdict.
- Only rows marked **verified** in the reference tables are used (see [Data policy](#data-policy)).

### Marketplace
- Listings with images, categories, search and suggestions, cart and checkout, saved items, farmer follows, reviews, compare, price alerts and discount prices.
- Orders, invoices and customer notifications.
- Guest checkout (no account): the order waits until an admin phones the buyer and confirms it; only then does the farmer see it. The guest follows the order with a secret tracking link.
- Farmer tools: dashboard, land plots and plantings, earnings, tips, complaints and profile.

### Pre-harvest matching
- Farmers post harvest forecasts. Buyers post demand requests.
- Matches move through stages: potential match, interest, awaiting harvest, quantity confirmed, available to order, converted.

### Prices
- Price page showing minimum, maximum and average by market, with date and source. It needs real price rows loaded into the `market_prices` table.

### AI assistants
| Assistant | What it does | Safeguards |
|---|---|---|
| **Dr. Krishi** (the one farm assistant) | One chat for photo diagnosis, handbook answers, live weather (Open-Meteo), climate history, monthly estimates, seasonal risk and general advice. Understands Bangla, English and Banglish. | A rule-based router picks the source for each question. Doses and product names come only from the handbook. |
| **Handbook engine** (Fosholi, inside Dr. Krishi) | Answers from a BARI handbook index using hybrid retrieval (BM25 plus dense embeddings with rank fusion). Older Fosholi chats appear in the same history. | A sentence is shown only if it cites a real passage and every number appears in the retrieved text. |
| **Photo diagnosis** | A vision model picks from a closed list of known problems. Code rules set the status. | No treatment, doses or products. EXIF and GPS data are removed from photos. |
| **Shop assistant** | Picks and explains products from database results. | Never orders anything, and falls back to a plain sorted list if the AI is unavailable. |
| **Guest AI demo** (home page) | A visitor without an account can ask Fosholi 3 text questions. | Counted on the server (signed session + database), only real answers count, per-IP and site-wide daily caps, no photos, nothing saved. |

LLM calls go through a provider chain (Groq by default, Gemini or Gemma as automatic fallback), and the model that answered is recorded.

### Monthly climate estimates

Dr. Krishi answers "this month" and "next month" questions for all 64 districts.

- Data lives in `data/reference/district_outlook.csv` and `district_usual.csv`; the models are trained in a separate climate project.
- Where no estimate exists, the past average is shown and labelled as such.
- For most measures the estimate is about as accurate as a plain historical average; humidity improves the most.
- Update the two CSV files every month, after the previous month's NASA POWER data is complete.

### Admin panel
Users, staff permissions, moderation, orders, finance with CSV export, complaints, announcements, articles, harvest oversight, sync monitor, analytics and an audit log.

### Accounts, security and offline
Phone and email accounts, password reset, hashed passwords, rate limiting, session cookies, optional API key for AI endpoints, and a service worker with offline drafts and sync.

---

## Where things are

| What | Where |
|---|---|
| **Website pages (frontend)** | `src/chashibondhu/web/templates/` (server-rendered Jinja2 HTML) and `src/chashibondhu/web/static/` (CSS, JS, service worker, images). There is no separate JavaScript framework app |
| **Backend entry point** | `src/chashibondhu/api/main.py` (FastAPI). It also mounts the website through `web/app.py` |
| **Backend logic** | `src/chashibondhu/web/`: `routes_*.py` (pages and endpoints), `repo_*.py` (database queries), `db.py` (connection), auth and security helpers |
| **Database schema** | `supabase/migrations/001_init.sql` to `013_guest_checkout.sql` (PostgreSQL on Supabase, about 33 tables) |
| **AI assistants** | `src/chashibondhu/assistant/` (LLM providers, retrieval, vision, guards) plus `web/drkrishi_tools.py` and `web/shop_assistant.py` |
| **Crop suitability engine** | `src/chashibondhu/crop_planning/` |
| **Verified reference knowledge** | `data/reference/*.csv` (in Git) |
| **Raw and processed data** | `data/raw`, `data/interim`, `data/processed` (not in Git) |
| **Pipeline scripts** | `scripts/` (about 30 runnable scripts) and `src/chashibondhu/data_pipeline/` |
| **Trained ML models** | None yet. `models/` only holds `.gitkeep` |
| **Tests** | `tests/` (39 files) |

---

## Project status

Status levels: Proposed, In development, Implemented, Tested, Deployed, Validated in real-world use.

| Module | Status | Notes |
|---|---|---|
| Data foundation (boundaries, names, land units, climate, soil) | Implemented | Fetch and build scripts in `scripts/` |
| Crop planning engine (rule-based) | Implemented | Limited by how many reference rows are verified |
| Marketplace and farmer tools | Implemented | |
| Pre-harvest matching | Implemented | |
| Price view | Implemented, needs data | No ingestion script for DAM or WFP prices yet |
| Dr. Krishi (with handbook and photo diagnosis) and shop assistants | Implemented | Fosholi needs a locally built handbook index |
| Admin panel | Implemented | |
| Deployment | Deployed (free tier) | Render web service plus Supabase database |
| Trained ML models (XGBoost / CatBoost + SHAP) | Proposed | `models/` is empty |
| Price forecasting | Proposed | |
| Surplus Produce Rescue | Proposed | Only a `discount_price` field exists so far |
| SMS notifications | Proposed | Console-only at present |
| Weather alerts | Proposed | |
| Voice input | Proposed | Only if it can be made reliable |


## Crop catalogue

Aman rice, Boro rice, maize, potato, tomato, mustard, mung bean, lentil, onion, watermelon.

First ML targets: maize, potato, tomato, mustard, Aman rice.

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Web UI | Jinja2 templates, Starlette sessions, vanilla JS and CSS, service worker |
| Database | Supabase (PostgreSQL), SQL migrations, psycopg |
| Data pipelines | pandas, GeoPandas, pyogrio, rasterio, pyarrow |
| Search and RAG | rank-bm25, sentence-transformers, PyMuPDF, bijoy2unicode |
| LLMs | Groq (primary), Gemini / Gemma (fallback) |
| External APIs | NASA POWER, CHIRPS, SoilGrids, Open-Meteo |
| Images | Pillow |
| Testing | pytest |
| Hosting | Render (web service), Supabase (database) |

---

## Data sources

| Source | Used for |
|---|---|
| NASA POWER (MERRA-2 / CERES) | Daily and monthly climate: temperature, rainfall, humidity, solar radiation |
| CHIRPS v3.0 | Monthly rainfall |
| SoilGrids 2.0 | Soil properties (model estimate, lower evidence weight than local zoning) |
| BARC crop zoning | Upazila-level land suitability by crop |
| COD-AB boundaries (BBS via OCHA/HDX) | Divisions, districts, upazilas |
| BARI Krishi Projukti Hatboi | Crop requirements, calendars, handbook assistant (internal use only, not redistributed) |
| BRRI, FAO ECOCROP, BJAR / BJA papers | Rice guidance, absolute crop limits, cropping systems |
| Ministry of Land | Land-unit conversions |
| Mendeley potato leaf dataset (CC BY 4.0) | Evaluating the photo helper |

Every dataset is recorded in [`docs/dataset_register.csv`](docs/dataset_register.csv) and `data/reference/sources.csv` with its source, license, coverage and limitations.

---

## Repository structure

```
configs/             settings
data/raw/            original downloads (not in Git)
data/interim/        partly cleaned data (not in Git)
data/processed/      final clean tables (not in Git)
data/reference/      small curated tables with sources (in Git)
docs/                dataset register, design notes, decision records
notebooks/           exploration (climate data preparation)
scripts/             runnable pipeline entry points
src/chashibondhu/
  api/               FastAPI app and JSON API (entry point: main.py)
  web/               website routes, templates, static files, repositories
  assistant/         LLM providers, retrieval, guards, vision
  crop_planning/     rule engine and reference loaders
  data_pipeline/     data builders
  common/ reference/ shared helpers and loaders
  marketplace/ surplus/ weather/   placeholders for upcoming modules
supabase/migrations/ database schema (001 to 013)
models/              trained models (not in Git)
tests/               automated tests
```

---

## Getting started

### 1. Install

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install "psycopg[binary]" psycopg_pool     # needed by the code, not yet listed in requirements.txt
```

The data-pipeline packages (GeoPandas, rasterio, pyarrow, sentence-transformers) are large. To run only the website, install the lighter set listed in [Deployment](#deployment).

### 2. Configure

Copy `.env.example` to `.env` and fill in the values the code actually reads (the example file still shows old MySQL variables):

| Variable | Purpose |
|---|---|
| `SUPABASE_DB_HOST`, `SUPABASE_DB_PORT`, `SUPABASE_DB_NAME`, `SUPABASE_DB_USER`, `SUPABASE_DB_PASSWORD`, `SUPABASE_DB_SSLMODE` | PostgreSQL connection |
| `WEB_SESSION_SECRET` | Long random text that keeps users logged in across restarts |
| `WEB_COOKIE_SECURE` | Set to `1` only when the site runs over https |
| `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_VISION_MODEL` | Primary LLM and vision model |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMMA_MODEL`, `GEMMA_VISION_MODEL` | Fallback models |
| `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_FALLBACK` | Optional generic OpenAI-compatible provider |
| `CHASHIBONDHU_API_KEY` | Optional key protecting the AI endpoints |
| `RAG_INDEX_DIR` | Location of the handbook index for Fosholi |
| `FOSHOLI_REASONING`, `CHASHIBONDHU_ALLOW_DRAFT_PROBLEMS`, `CHASHIBONDHU_ROOT`, `CB_DELIVERY_FEE` | Optional tuning and paths |
| `CB_DEMO_IP_DAILY`, `CB_DEMO_GLOBAL_DAILY` | Optional guest AI demo caps per 24 hours (defaults 10 answers per IP, 150 site-wide) |
| `CB_GUEST_OPEN_MAX` | Optional: most guest orders waiting for a phone check at once (default 100) |

Never commit `.env`.

### 3. Create the database

Open the Supabase SQL editor and run the files in `supabase/migrations/` in numeric order (`001_init.sql` to `013_guest_checkout.sql`). Then create an admin user:

```bash
python scripts/create_admin.py
```

### 4. Run

The website is mounted onto the API app, so there is one entry point:

```bash
uvicorn chashibondhu.api.main:app --app-dir src --reload
```

Open `http://127.0.0.1:8000`. API documentation is at `/docs`.

### 5. Test

```bash
pytest
```

---

## Deployment

The live demo runs on **Render** (web service) with **Supabase** (database).

**Render settings**
- Build command: `pip install -r requirements-web.txt`
- Start command: `uvicorn chashibondhu.api.main:app --app-dir src --host 0.0.0.0 --port $PORT`
- Environment: add every variable from the table above in the Render dashboard.

**Use a lighter requirements file for hosting.** The data-pipeline packages do not fit a 512 MB free instance. Create `requirements-web.txt` with, for example:

```
fastapi
uvicorn
pydantic
jinja2
itsdangerous
python-multipart
python-dotenv
requests
pillow
numpy
pandas
rank-bm25
psycopg[binary]
psycopg_pool
```

Add `pymupdf` and `bijoy2unicode` only if the web code needs them. `sentence-transformers` is optional: without it the handbook assistant can still use keyword search.

**Free-tier behaviour to expect**
- A Render free service spins down after 15 minutes without traffic and shows a loading page for about a minute while it wakes up. A free uptime monitor that calls `/api/health` every 5-10 minutes keeps it awake, or use a paid instance for demos.
- The disk is ephemeral. Do not rely on `data/uploads/` for listing images in production. Save uploads to Supabase Storage and keep the image URL in the database.
- Free Supabase projects can pause after a period of inactivity. Check the dashboard before a demo.

---

## Data pipeline

Data files are not committed. Typical order:

```bash
python scripts/build_admin_reference.py     # boundaries and names
python scripts/fetch_nasa_power.py          # NASA POWER climate
python scripts/build_climatology.py         # monthly climatology
python scripts/fetch_chirps.py && python scripts/build_chirps_rainfall.py
python scripts/fetch_soilgrids.py && python scripts/build_soil_features.py
python scripts/fetch_barc_cropzoning.py && python scripts/build_barc_cropzoning.py
python scripts/validate_reference.py        # check curated tables
python scripts/run_suitability.py           # try the crop engine
```

Check each script's header for its arguments and required inputs. To build the Fosholi handbook index (the source PDF is internal use only and is not in this repository):

```bash
python scripts/build_rag_index.py
```

---

## Data policy

- Raw and processed data files are not committed. Every dataset is listed in `docs/dataset_register.csv`.
- **No fabricated or LLM-generated data is used as ground truth.**
- Curated knowledge rows carry source, page, status (`todo`, `draft`, `verified`) and verifier. The engine uses only `verified` rows (see `docs/decisions/0004-curated-knowledge-provenance.md`).
- Secrets go in `.env`, never in Git.
- Copyrighted material such as the BARI handbook is used for internal retrieval only and is not redistributed.

---

## Responsible AI

- **Grounded:** assistant sentences must cite retrieved passages, and numbers must appear in the sources.
- **No prescriptions:** no doses, mixing rates, fertilizer or pesticide names from the general AI answer; these come only from the handbook.
- **Honest uncertainty:** the engine returns "unknown" or "insufficient verified knowledge" instead of guessing. Disease risk is stated as seasonal possibility, not a diagnosis.
- **Clear labels:** past climate is shown as historical; monthly estimates are marked as estimates, not daily forecasts.
- **Privacy:** photos have EXIF and GPS removed, and secrets and reset tokens are not logged.
- **Human control:** matches are interest only, the shop assistant never orders, and draft knowledge never reaches users.

---
