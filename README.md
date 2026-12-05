# Arbitrate AI — Merchant Chargeback & Friendly-Fraud Arbitrator

Full-stack chargeback arbitration platform that helps online merchants monitor orders across connected payment gateways, detect hard-fact contradictions in disputed transactions, orchestrate investigations with **LangGraph + Gemini**, and export bank-ready **PDF + JSON Representment Packets**.

## Architecture

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS v4 (high-contrast matte-dark Merchant Command Center).
- **Backend (`backend/`)**: Python, FastAPI, SQLAlchemy 2.0 (PostgreSQL in Docker / SQLite out-of-the-box locally), LangGraph, `google-genai`, ReportLab PDF generator.
- **Security**:
  - **AES-256-GCM Envelope Encryption** (`backend/app/security/crypto.py`): Per-record DEK wrapped by master KEK for gateway API credentials at rest.
  - **HMAC-SHA256 Webhook Verification** (`backend/app/security/webhook_auth.py`): Replay-window protected `X-Arbitrate-Signature` verification.
- **Arbitration Pipeline (`backend/app/agents/`)**:
  `ingest_dispute` → `collect_evidence` → `evaluate_contradictions` → `generate_rebuttal` → `compile_packet`

## Quick Start (Local Development)

### 1. Environment Variables
Copy `.env.example` to `.env` (optional for local dev; defaults work out-of-the-box with SQLite and deterministic rebuttal fallback if `GOOGLE_API_KEY` is unset):
```bash
cp .env.example .env
```
Set `GOOGLE_API_KEY` in `.env` to enable live Gemini (`gemini-2.5-flash`) rebuttal drafting.

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
On first startup, Arbitrate AI automatically seeds 2 connected gateways, 3 monitored orders, and 3 pre-analyzed dispute cases (including `10.4_UNAUTHORIZED` and `13.1_ITEM_NOT_RECEIVED` friendly-fraud scenarios).

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Docker Compose (PostgreSQL + Redis + Backend + Frontend)
```bash
docker compose up --build
```

## Running Tests
```bash
cd backend
pytest -v
```
