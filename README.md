# Vietnamese Medical NER

**English** | [Tiếng Việt](README.vi.md)

Named-entity recognition for Vietnamese medical text, with a web app for crawling articles, annotating them collaboratively and reviewing the labels.

![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)

## Contents

- [Features](#features)
- [Entity types](#entity-types)
- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Usage](#usage)
- [Training PhoBERT](#training-phobert)
- [Testing](#testing)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)

## Features

- **Ensemble NER**: a fine-tuned PhoBERT model, a medical dictionary and regex rules vote on every entity.
- **Text or URL input**: paste text or give an article URL, and the page is fetched, cleaned and analysed.
- **Crawler**: discovers and crawls Vietnamese health sites (Sức khỏe & Đời sống, Vinmec) into PostgreSQL.
- **Processing pipeline**: sentence segmentation, normalisation, semantic de-duplication and quality filtering.
- **Annotation workflow**: an admin assigns articles to experts, experts label them with model suggestions, and reviewers confirm or reject the labels.
- **Human-in-the-loop training**: labelled data is exported to BIO format to fine-tune PhoBERT again.

## Entity types

| Label | Meaning | Examples |
|---|---|---|
| `DISEASE` | Disease | viêm phổi, tiểu đường, ung thư gan |
| `SYMPTOM` | Symptom | sốt cao, ho có đờm, đau đầu |
| `DRUG` | Drug | paracetamol, amoxicillin, insulin |
| `TREATMENT` | Treatment | phẫu thuật, hóa trị liệu, vật lý trị liệu |
| `BODY_PART` | Body part / organ | phổi, tim, gan |
| `TEST` | Medical test | chụp X-quang, xét nghiệm máu |
| `VALUE` | Measurement / value | 39 độ C, 120/80 mmHg |
| `DATE` | Time expression | 3 ngày, tháng 4/2026 |

`VALUE` and `DATE` come only from the PhoBERT model; the dictionary and the rules cover the first six types.

## Architecture

```mermaid
flowchart LR
    UI["React 19 + Vite<br/>(frontend)"] -->|REST /api| API["FastAPI<br/>(backend)"]
    API --> ENS["NER ensemble"]
    ENS --> PB["PhoBERT<br/>weight 1.5"]
    ENS --> DI["Dictionary<br/>weight 1.0"]
    ENS --> RB["Rules<br/>weight 0.7"]
    API --> CR["Crawler<br/>httpx + trafilatura"]
    API --> PL["Pipeline<br/>segment · normalise · dedup"]
    API --> DB[("PostgreSQL 16")]
    CR --> DB
    PL --> DB
```

**Ensemble voting.** Each extractor returns spans with a confidence score. Overlapping spans of the same type are grouped. The group's score is the weighted mean of its members' confidences (weights above), and groups scoring below `0.4` are dropped. The `source` field of each result lists the extractors that agreed, for example `dictionary+rule_based`.

If no trained model exists in `backend/models/phobert-medical/final_model`, the backend logs `[PhoBERT] Model not found` and runs with the dictionary and the rules only.

**Tech stack**

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 8, Axios, ESLint 10 |
| Backend | FastAPI, SQLAlchemy 2.1 (async), Alembic, Pydantic 2 |
| ML / NLP | PyTorch, Transformers 5, PhoBERT (`vinai/phobert-base`), underthesea, scikit-learn |
| Crawling | httpx, BeautifulSoup + lxml, trafilatura |
| Auth | JWT (PyJWT, HS256), bcrypt |
| Database | PostgreSQL 16 |
| Deployment | Docker Compose, Nginx |

## Getting started

### Prerequisites

- Python **3.12**
- Node.js **20.19+** (24 recommended)
- Docker (for PostgreSQL), or a local PostgreSQL 14+
- Optional: an NVIDIA GPU to train PhoBERT

### 1. Clone

```bash
git clone https://github.com/YaoMing-dev/AI_NLP.git
cd AI_NLP/medical-ner
```

### 2. Start PostgreSQL

```bash
docker compose up -d postgres
```

This creates database `medical_ner` with user `medical_user` and password `change_me` on port `5432`. If another PostgreSQL already uses 5432, see [Troubleshooting](#troubleshooting).

### 3. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp ../.env.example .env              # then edit .env (see Configuration)
alembic upgrade head                 # create the schema
python scripts/seed_admin.py         # creates admin / admin123: change it after first login
uvicorn app.main:app --reload --port 8000
```

The API runs at <http://localhost:8000>, with interactive docs at <http://localhost:8000/docs>.

### 4. Sample data (optional)

The full dump (`medical_ner_data.sql`, ~570 MB: 1,240 articles and 28,653 sentences) is not stored in git. Load it with the import script. **Do not** run `psql -f` directly: the dump is data-only and predates the current schema, so a raw import leaves the API returning HTTP 500.

```bash
# from medical-ner/backend, venv active, empty database
scripts/import_dump.sh path/to/medical_ner_data.sql

# with a local PostgreSQL instead of the docker container
PSQL="psql -h localhost -U medical_user -d medical_ner" scripts/import_dump.sh path/to/medical_ner_data.sql
```

The script creates the schema, adapts the old data and imports everything in a single transaction.

### 5. Frontend

```bash
cd ../frontend
npm install
npm run dev
```

Open <http://localhost:5173> and log in. The dev server proxies `/api` to `http://127.0.0.1:8000`.

### Full stack with Docker Compose (server)

`docker-compose.yml` is the production setup: Nginx serves the built frontend over HTTPS and proxies `/api` to the backend. Before the first run:

1. Replace `your-domain.example` in `frontend/nginx.conf` with your domain.
2. Issue a Let's Encrypt certificate on the host (`/etc/letsencrypt` is mounted read-only).
3. Create `medical-ner/.env` with `SECRET_KEY=$(openssl rand -hex 32)`.

```bash
docker compose up -d --build
```

The backend container runs `alembic upgrade head` on start. For local development, use the steps above instead: Nginx will not start without the certificate.

## Configuration

`backend/.env` is read regardless of the working directory.

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | yes | e.g. `postgresql+asyncpg://medical_user:change_me@localhost:5432/medical_ner` |
| `SECRET_KEY` | yes | Signs login tokens. In production it must be random and at least 32 characters, or the app refuses to start. Generate one with `openssl rand -hex 32`. |
| `ENVIRONMENT` | no | `development` (default) or `production` |
| `DEBUG` | no | `true` / `false` |
| `ALLOWED_ORIGINS` | no | CORS origins as a JSON list; defaults to `http://localhost:3000` and `http://localhost:5173` |

Frontend: set `VITE_API_URL` when the API is not served from the same origin as the UI.

## Usage

### Roles

| Role | Can do |
|---|---|
| `admin` | Dashboard, manage users, import articles and assign them to experts, crawl and run the pipeline |
| `chuyen_gia` (expert) | Label assigned articles, with model suggestions unless blind mode is on |
| `reviewer` | Confirm or reject submitted labels |

A user can hold several roles. New users start as `chuyen_gia`. An admin can change roles in user management, and a user can request admin rights from the UI, which an existing admin approves or rejects.

### Annotation workflow

1. An admin imports articles (or crawls them) and assigns them to one or more experts.
2. An expert opens an article, accepts or edits the suggested entities, saves drafts and submits.
3. A reviewer confirms or rejects the submission. Confirmed work can no longer be edited.
4. Labelled data is exported (`scripts/export_labeled_data.py`, or the per-article JSON/CSV export) for training.

### API overview

All endpoints except `/api/health` and `/api/auth/login` require `Authorization: Bearer <token>`.

| Prefix | Purpose | Access |
|---|---|---|
| `POST /api/auth/login`, `GET /api/auth/me` | Login, current user | public / user |
| `POST /api/ner/analyze-text`, `/analyze-url` | Run the NER ensemble | user |
| `/api/labeling/*` | Articles, assignments, submissions, review | user, with role checks |
| `/api/feedback/*` | Corrections queue and export | user / admin |
| `/api/role-requests/*` | Request and approve roles | user / admin |
| `/api/users/*`, `/api/admin/*` | User management, statistics | admin |
| `/api/crawl/*`, `/api/pipeline/*` | Crawling and processing jobs | admin |

Example:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s -X POST localhost:8000/api/ner/analyze-text \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"text":"Bệnh nhân bị viêm phổi, sốt cao và ho có đờm."}'
```

`analyze-text` accepts up to 100,000 characters. `analyze-url` only fetches public http(s) addresses; private, loopback and link-local targets are refused, including through redirects.

## Training PhoBERT

1. `vinai/phobert-base` is a **gated** model on Hugging Face. Accept its terms on the model page, then log in once:
   ```bash
   huggingface-cli login
   ```
2. Training data lives in `backend/data/training/{train,val,test}.json` (BIO tags, 17 labels). It is git-ignored. `scripts/train_from_new_data.py` rebuilds it from labelled JSON files.
3. Train (from `backend/`):
   ```bash
   python scripts/train_phobert.py          # 5 epochs, lr 2e-5, batch 16
   python scripts/evaluate_model.py         # seqeval precision / recall / F1 on test.json
   ```
   The model is saved to `models/phobert-medical/final_model`. Restart the API to load it.

**GPU.** The runtime `requirements.txt` pins torch built for CPU, which is enough to serve the API. To train on a GPU, install torch from the matching CUDA index in a separate virtualenv. RTX 50-series cards (sm_120) need CUDA 12.8 or newer:

```bash
python -m venv .venv-train && source .venv-train/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cu128
grep -v '^torch==' requirements.txt | pip install -r /dev/stdin accelerate
```

## Testing

```bash
cd medical-ner/backend
pytest                                            # unit tests, no DB or network needed
python tests/smoke_api.py --compare tests/baseline.json   # end-to-end, needs a running API + imported dump

cd ../frontend
npm run lint && npm run build
```

The unit tests cover the extractors, label alignment in the trainer and the PhoBERT extractor (on a tiny PhoBERT built locally, so nothing is downloaded), password hashing and tokens, and the URL guard.

## Deployment

`medical-ner/deploy.sh` syncs the project to a Linux server over SSH and runs Docker Compose there:

```bash
./deploy.sh ~/.ssh/key.pem ubuntu@SERVER_IP
```

- On the first deploy it generates a random `SECRET_KEY` in the server's `.env` and keeps it on later deploys.
- Local virtualenvs, `.env` files and `docker-compose.override.yml` are never uploaded.
- A trained model is uploaded when present locally. The server's copy is never deleted.

## Project structure

```
medical-ner/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, router registration
│   │   ├── config.py          # settings from backend/.env
│   │   ├── auth.py            # JWT, bcrypt, role helpers
│   │   ├── routers/           # auth, ner, labeling, feedback, users, admin, crawler, pipeline, role_requests
│   │   ├── models/            # SQLAlchemy models
│   │   ├── ml/                # ensemble.py, trainer.py, extractors/{phobert,dictionary,rule_based}.py
│   │   ├── crawler/           # discovery, crawling, site adapters (suckhoedoisong, vinmec)
│   │   ├── pipeline/          # segmentation, normalisation, de-duplication
│   │   └── utils/             # url_guard (SSRF protection), logging, metrics
│   ├── alembic/               # database migrations
│   ├── data/                  # dicts/, domain/, listsite/, sql/ (dump goes here, git-ignored)
│   ├── models/                # trained PhoBERT (git-ignored)
│   ├── scripts/               # CLI: import_dump.sh, seed_admin, crawl, train, evaluate, export
│   └── tests/                 # pytest suite + smoke_api.py
├── frontend/
│   └── src/                   # App.jsx, components/, contexts/AuthContext, services/api.js
├── docker-compose.yml
└── deploy.sh
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `password authentication failed` while PostgreSQL runs in Docker | Another PostgreSQL already listens on 5432. Map the container to another port in an untracked `docker-compose.override.yml` (`ports: !override ["5433:5432"]`) and use `localhost:5433` in `DATABASE_URL`. |
| API returns 500 after importing the dump | The dump was loaded with `psql -f`. Recreate the database and use `scripts/import_dump.sh`. |
| `You are trying to access a gated repo` | Accept the `vinai/phobert-base` terms on Hugging Face and run `huggingface-cli login`. Training and the `/api/pipeline/process` de-duplication step both need it. |
| `sm_120 is not compatible with the current PyTorch installation` | Install torch from the `cu128` index (see [Training PhoBERT](#training-phobert)). |
| `docker compose` says `Set SECRET_KEY` | Create `medical-ner/.env` containing `SECRET_KEY=<random 32+ chars>`. |

## Known limitations

- The NER, crawl and pipeline pages exist in the frontend but no role is given those tabs, so they are only reachable through the API.
- When several extractors agree, the confidence is their weighted *mean*. Agreement can therefore score lower than the dictionary alone (for example 0.88 instead of 1.0).
- No trained model is shipped. Without one, results come from the dictionary and the rules only.
- `npm run lint` reports 20 React Compiler advisories as warnings.

## License

No license file has been added yet. Until one is, all rights are reserved by the author.
