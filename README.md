# ClauseGuard HITL — NDA & Vendor Contract Risk Screener

**ClauseGuard HITL** is a full-stack legal-tech application that screens NDAs and Vendor MSAs, segments contracts into clauses, predicts clause-level risk (`Green`, `Red`, `Amber`) with calibrated confidence scores, and routes low-confidence or user-flagged clauses to a **Legal Subject Matter Expert (SME)** for Human-in-the-Loop (HITL) review.

---

## Features
1. **Intake Contract Screener (Business User View — `/`):**
   - Upload **PDF** (`pypdf`), **DOCX** (`python-docx`), paste raw contract text, or test immediately with **3 one-click sample contracts**.
   - Adjustable **HITL Confidence Gate** slider (default `85%`) and Contract Type selector (`Mutual NDA`, `One-Way NDA`, `Vendor MSA`).
   - Interactive **Split-Screen Triage View** with synchronized Green/Red/Amber highlighting, **Extracted Key Fields**, **Anomaly & Playbook Alerts**, risk explanations, suggested fallback clauses, manual SME escalation, and **Markdown / HTML Redline Risk Report** export.
2. **Portfolio & Batch ZIP Explorer (`/portfolio`):**
   - Bulk-screen `.zip` archives or multiple PDF/DOCX/TXT contracts at once, inspect a cross-contract **Extracted Fields Comparison Matrix**, review **Portfolio Anomaly Alerts**, and export to **CSV**.
3. **Playbook Studio (`/playbook`):**
   - User-editable corporate `PlaybookRule` editor (customize Green/Red stances, fallback wording, `max_notice_days` limits, and custom keyword-triggered rules persisted in SQLite).
4. **Approval & Legal SME Review Queue (`/sme-queue`):**
   - Displays escalated Amber, anomaly-flagged, and business-flagged clauses with previous/next clause context, extracted spans (with 1-click verification), top predicted AI labels, and verdict controls (**Approve (Safe)**, **Reject (High Risk)**, **Request Redline**).
5. **Evaluation & Metrics Dashboard (`/evaluation`):**
   - Live SQLite telemetry pre-seeded with 15 realistic historical SME reviews: Automation Rate, AI vs. SME Agreement Rate, 3x3 Confusion Matrix, Escalation Breakdown by Clause Category, and **CSV Export**.
6. **Help, User Guide & Model Methodology (`/help` & [HOW_IT_WORKS.md](HOW_IT_WORKS.md)):**
   - Role-based step-by-step walkthroughs plus full documentation of ContractNLI, CUAD, `nlpaueb/legal-bert-base-uncased`, post-hoc Temperature Scaling, and mathematical foundations.
7. **Dual-Mode Inference Engine:**
   - **Instant Mode (Default):** Calibrated hybrid TF-IDF + Logistic Regression trained at startup in `< 1s` on CUAD/ContractNLI patterns.
   - **Deep Learning Mode:** Fine-tuned `nlpaueb/legal-bert-base-uncased` via `ml/train_model.py`.

---

## Quick Start (One-Command Setup & Run)

### Prerequisites
- Python 3.11+
- Node.js 18+ & npm

### 1. Setup & Build
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd frontend; npm install; npm run build; cd ..
```

*(On macOS/Linux, activate `.venv/bin/activate` and run `pip install -r backend/requirements.txt`.)*

### 2. Run the Application (Single Server, Zero CORS)
```powershell
.\.venv\Scripts\python.exe run.py
```
Open **http://127.0.0.1:8000** in your browser. FastAPI serves both the REST API (`/api/*`) and the compiled React frontend.

### Optional: Frontend Hot-Reload Dev Mode
Run FastAPI on port `8000` and Vite on port `5173` (already proxied via `frontend/vite.config.js`):
```powershell
# Terminal 1
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload

# Terminal 2
cd frontend; npm run dev
```

---

## Running Tests
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_api.py -v
```

---

## Project Structure
```text
├── backend/
│   ├── main.py            # FastAPI endpoints, playbook/portfolio APIs, report/CSV export, SPA serving
│   ├── database.py        # SQLite + SQLAlchemy setup
│   ├── models.py          # ORM tables (Contract, Clause, PlaybookRule, ExtractedField, AnomalyFinding, SMEReviewLog)
│   ├── parser.py          # PDF, DOCX, TXT extraction & clause segmentation
│   ├── inference.py       # Dual-mode calibrated risk classifier + PlaybookRule overrides
│   ├── extractor.py       # Kira-style structured field extractor
│   ├── anomaly.py         # Luminance-style portfolio anomaly & playbook breach engine
│   ├── seed_data.py       # 3 sample contracts, seed training corpus, 15 SME reviews, default PlaybookRules
│   └── requirements.txt
├── ml/
│   ├── dataset_prep.py    # ContractNLI & CUAD preprocessing and label mapping
│   ├── train_model.py     # Legal-BERT fine-tuning + Temperature Scaling calibration
│   ├── requirements_ml.txt
│   └── README_TRAINING.md
├── frontend/              # React + Vite + Tailwind CSS v4 UI
├── tests/
│   └── test_api.py        # End-to-end pytest verification suite
├── HOW_IT_WORKS.md        # Non-technical & mathematical working guide
└── run.py                 # Single-command launcher
```
