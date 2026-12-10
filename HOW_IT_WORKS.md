# ClauseGuard HITL — Technical & Non-Technical Working Guide

This document explains how **ClauseGuard HITL** works at two levels:
1. **[Part 1: Plain-English Guide](#part-1-plain-english-guide-for-non-technical-audiences)** — designed for business stakeholders, founders, and legal operations teams.
2. **[Part 2: Deep Technical & Mathematical Architecture](#part-2-technical--mathematical-specification-for-academic--ml-review)** — designed for professors, machine learning engineers, and technical reviewers.

---

## Part 1: Plain-English Guide (For Non-Technical Audiences)

### 1.1 The Problem It Solves
Small businesses regularly sign Non-Disclosure Agreements (NDAs) and Vendor Service Agreements (MSAs), often without an in-house legal team. Having an outside attorney read every paragraph of every routine contract is slow and expensive—yet signing a bad clause (such as *unlimited financial liability* or letting a vendor *train AI on your confidential data forever*) can be catastrophic.

**ClauseGuard HITL** solves this using **Human-in-the-Loop (HITL) AI**: instead of replacing lawyers or letting AI guess blindly, the platform handles the obvious cases automatically and calls in a human legal expert **only when the AI is uncertain or the user asks for help**.

Think of it like **airport security screening**:
- **Green Lane (Safe / Standard):** Clearly harmless, routine paragraphs pass straight through automatically.
- **Red Lane (Clear Danger):** Obviously risky terms (like uncapped liability or 3-year silent auto-renewals) are immediately flagged with a plain-English warning and a safer replacement paragraph.
- **Amber Lane (Uncertain / Grey Area):** Whenever a clause uses tricky, vague, or mixed legal phrasing—and the AI is **less than 85% confident**—the system stops and routes that specific paragraph to a **Legal Subject Matter Expert (SME)** for human judgment.

---

### 1.2 How a Contract Moves Through the Platform (Step by Step)
1. **Upload or Select a Contract:** A business user drops in a PDF, Word document (`.docx`), pastes raw text, or clicks one of the 3 built-in sample contracts.
2. **Automatic Clause Splitting:** The platform reads the document and breaks it into individual numbered sections or paragraphs (clauses).
3. **AI Risk & Confidence Scoring:** Each clause is compared against known safe and risky contract patterns. For every clause, the AI decides two things:
   - *What kind of clause is this?* (e.g., *Confidentiality Scope*, *Uncapped Liability*, *Perpetual Data License*, *Auto-Renewal*).
   - *How sure am I?* (a calibrated confidence score from `0%` to `100%`).
4. **The 85% Confidence Gate:**
   - If confidence is **85% or higher**, the clause is automatically marked **Green** (Safe) or **Red** (High Risk).
   - If confidence is **below 85%**, the AI refuses to guess and marks the clause **Amber**, placing it directly into the **Legal SME Review Queue**.
   - Business users can also manually check a **Flag** box on any Red (or Green) clause to ask an SME for a second opinion.
5. **Legal SME Review:** The lawyer opens the **Legal SME Queue**. Instead of reading a 10-page contract, they see only the escalated clause, the paragraph right before it and right after it for context, and the AI's top guesses. The SME clicks **Approve (Safe)**, **Reject (High Risk)**, or **Request Redline**, writes a short note, and submits.
6. **Live Update & Report Card:**
   - The business user's contract screen updates immediately with the lawyer's decision.
   - An **Evaluation Dashboard** automatically tracks how often the AI didn't need human help (**Automation Rate**) and how often the AI and the human lawyer agreed (**AI vs. SME Agreement Rate**).

---

### 1.3 Is an AI Model Actually Being Trained?
**Yes—there are actually two model modes built into the platform:**

1. **Instant Mode (Runs Automatically on Startup):**
   - Because training a giant neural network on a normal laptop CPU can take hours and requires downloading gigabytes of files, ClauseGuard ships with a fast, lightweight machine learning model (`TF-IDF + Logistic Regression`).
   - Every time the server starts, this model **trains itself in under a second** on 71 curated legal clause examples modeled after real NDA and commercial contract datasets. This makes the app usable immediately out of the box.
2. **Deep Learning Mode (`Legal-BERT` — Trained via Script on GPU):**
   - For full-scale research or production deployment, the `/ml` folder contains a complete PyTorch deep learning training pipeline using **Legal-BERT** (`nlpaueb/legal-bert-base-uncased`), a specialized AI language model pre-trained on 12 GB of legal documents.
   - Once trained on a GPU (locally or on Google Colab) using real public legal datasets (**ContractNLI** and **CUAD**), the saved model weights can be dropped into `ml/checkpoints/legalbert_clauseguard/` and switched on in the top navigation bar.

---

### 1.4 What Data Does It Learn From?
- **Built-in Instant Mode Seed Corpus:** 71 carefully written legal clauses spanning 9 common NDA/MSA risk categories, plus 15 realistic historical SME review logs so the evaluation dashboard works on day one.
- **Full Research Datasets (for `Legal-BERT` training):**
  - **ContractNLI:** 607 real Non-Disclosure Agreements annotated by legal experts for confidentiality obligations and exceptions.
  - **CUAD (Contract Understanding Atticus Dataset):** 510 real commercial contracts labeled by attorneys across 41 high-stakes legal clause types (such as uncapped liability, auto-renewal, IP assignment, and non-competes).

---

### 1.5 Portfolio ZIPs, Dynamic Playbook Rules & Anomaly Alerts (New Capabilities)
- **User-Editable Playbook Studio (`/playbook`):** Instead of hardcoding company rules in code, legal/business users can edit each rule's risk stance (`Green`/`Red`), fallback wording, maximum notice window (e.g., `30 days` for auto-renewal), or add custom keyword-triggered rules in the UI—and screening respects changes immediately without retraining.
- **Portfolio & Batch ZIP Explorer (`/portfolio`):** Users can upload a `.zip` archive or folder of PDF/DOCX/TXT contracts (or load the 3-contract demo portfolio) via `POST /api/portfolio/upload-zip` to extract structured key fields (*Governing Law, Liability Cap, Renewal Notice Window, Confidentiality Survival, Data/AI Training Rights, Indemnification Posture*) into a searchable comparison table and CSV export.
  - *Training Dataset vs. User Portfolio Corpus:* **ContractNLI / CUAD** teach the AI model how to classify clauses; the **ZIP/folder** you upload is your unlabeled *analysis corpus* that ClauseGuard screens, extracts fields from, and uses as a baseline for anomaly detection.
- **Anomaly Engine:** Every screened contract is compared against your portfolio baseline and Playbook limits to flag **Playbook Breaches** (e.g., 90-day renewal notice vs. 30-day limit), **Missing Safeguards** (e.g., missing Governing Law or Vendor MSA Data Deletion), **Portfolio Deviations**, and **Numeric Outliers**.

---

## Part 2: Technical & Mathematical Specification (For Academic & ML Review)

### 2.1 System Architecture & Execution Pipeline
ClauseGuard HITL is structured as a decoupled full-stack system with zero-CORS SPA serving and SQLite persistence:

| Layer | File(s) | Responsibility |
| :--- | :--- | :--- |
| **Ingestion & Segmentation** | `backend/parser.py` | Extracts raw text from `.pdf` (`pypdf`), `.docx` (`python-docx`, including tables), and `.txt`; segments clauses via hierarchical regex (`SECTION`/`ARTICLE`/`CLAUSE`, multi-level numbering, all-caps titles) and merges orphan headings. |
| **Inference Engine** | `backend/inference.py` | `DualModeInferenceEngine` supporting `instant` (CPU TF-IDF + Logistic Regression) and `legalbert` (`nlpaueb/legal-bert-base-uncased`) with temperature-scaled probabilities, live `PlaybookRule` overrides, and selective abstention (`Amber`). |
| **Structured Field Extraction** | `backend/extractor.py` | Extracts key commercial metadata spans (`Governing Law`, `Liability Cap`, `Renewal Term`, `Renewal Notice Window`, `Confidentiality Survival`, `Payment Terms`, `Data & AI Training Rights`, `Indemnification Posture`) with normalized numeric values. |
| **Portfolio Anomaly Engine** | `backend/anomaly.py` | Compares each screened contract against SQLite portfolio norms & playbook limits, surfacing `Playbook Breach`, `Missing Safeguard`, `Portfolio Deviation`, and `Numeric Outlier` findings. |
| **API & Triage State** | `backend/main.py` | FastAPI endpoints for single/batch/ZIP document screening, dynamic threshold re-routing, Playbook CRUD, SME verdict logging, live confusion-matrix telemetry, and Markdown/HTML/CSV exports. |
| **Persistence** | `backend/database.py`, `backend/models.py` | SQLAlchemy ORM over SQLite (`Contract`, `Clause`, `PlaybookRule`, `ExtractedField`, `AnomalyFinding`, `SMEReviewLog`). |
| **ML Training Pipeline** | `ml/dataset_prep.py`, `ml/train_model.py` | Downloads/maps ContractNLI & CUAD to a unified 9-class taxonomy, fine-tunes Legal-BERT with class-weighted loss, and calibrates logits via post-hoc Temperature Scaling. |

---

### 2.2 Risk Taxonomy & Dataset Mapping

#### Unified 9-Class Taxonomy (`backend/seed_data.py`)
ClauseGuard consolidates NDA and commercial MSA risk screening into $`K = 9`$ mutually exclusive categories mapped to default binary risk dispositions $`r(k) \in \{\text{Green}, \text{Red}\}`$:

| Category ($`k`$) | Default Risk $`r(k)`$ | Instant Seed Count | Representative Legal Signal |
| :--- | :---: | :---: | :--- |
| `Standard / Safe` | Green | 15 | Mutual 12-month liability caps, severability, force majeure, 30-day termination for convenience |
| `Confidentiality Scope` | Green | 10 | Standard public-domain/prior-knowledge exclusions, reasonable care, 3–5 yr survival |
| `Governing Law & Venue` | Green | 6 | Standard domestic governing law & mutually agreed courts |
| `Uncapped Liability` | Red | 8 | Unlimited buyer liability, waiver of damage caps, asymmetric \$100 vendor cap |
| `One-Sided Indemnification` | Red | 7 | Unilateral defense/indemnity without reciprocal IP infringement indemnity |
| `Perpetual Data License` | Red | 7 | Irrevocable, royalty-free rights to retain, monetize, or train AI/ML on Customer Data |
| `Auto-Renewal` | Red | 6 | Multi-year evergreen lock-ins with 60–120 day notice traps and price uplifts |
| `Non-Compete / Exclusivity` | Red | 6 | Multi-year category exclusivity or restriction against evaluating competing tools |
| `IP Ownership & Assignment` | Red | 6 | Assignment of customer-built integrations, custom scripts, or feedback IP to vendor |
| **Total Seed Corpus** | — | **71** | Derived from ContractNLI & CUAD clause patterns |

#### Public Benchmark Integration (`ml/dataset_prep.py`)
When preparing data for `Legal-BERT` training (`python -m ml.dataset_prep --source all`):
1. **ContractNLI (`kiddothe2b/contract-nli`):** Consists of 607 NDAs paired with 17 NLI hypotheses. Premises labeled *Entailment* (`0`) or *Contradiction* (`1`) are mapped via `CONTRACTNLI_MAP` (mapping `nda-1..17` hypothesis IDs to `Confidentiality Scope`, `Perpetual Data License`, `IP Ownership & Assignment`, `Non-Compete / Exclusivity`, `Governing Law & Venue`, and `Standard / Safe`).
2. **CUAD (`theatticusproject/cuad`):** Consists of 510 commercial contracts across 41 QA-formatted clause labels. Non-empty answer spans are mapped via `CUAD_TO_CLAUSEGUARD` (e.g., *Uncapped Liability* → `Uncapped Liability`, *Cap On Liability* → `Standard / Safe`, *Irrevocable Or Perpetual License* → `Perpetual Data License`, *Renewal Term* / *Notice Period To Terminate Renewal* → `Auto-Renewal`).
3. **Stratified Splitting:** `build_splits()` partitions records per label into **70% train / 15% validation / 15% test** (`val_ratio=0.15`, `test_ratio=0.15`, `seed=42`).

---

### 2.3 Mathematical Foundations

#### A. Instant Mode: Sublinear TF-IDF + Balanced Multinomial Logistic Regression
Given a clause document $`d`$, `TfidfVectorizer` extracts unigrams and bigrams (`ngram_range=(1, 2)`, `max_features=8000`, English stop-word removal) with sublinear term frequency scaling:

```math
\text{tf}(t, d) = \begin{cases} 1 + \ln(f_{t,d}) & \text{if } f_{t,d} > 0 \\ 0 & \text{otherwise} \end{cases}, \qquad \text{idf}(t) = \ln\!\left(\frac{1 + N}{1 + \text{df}(t)}\right) + 1
```

Each document vector is $`L_2`$-normalized ($`\|\mathbf{x}\|_2 = 1`$). On startup (`_fit_instant_model`), a regularized multinomial logistic regression classifier (`C=7.5`, `class_weight='balanced'`) solves:

```math
\min_{\mathbf{W}, \mathbf{b}} \frac{1}{2}\|\mathbf{W}\|_F^2 + C \sum_{i=1}^{N} w_{y_i} \left[ -z_{i, y_i} + \ln \sum_{k=1}^{K} \exp(z_{i, k}) \right], \qquad z_{i, k} = \mathbf{w}_k^\top \mathbf{x}_i + b_k
```

where balanced class weights $`w_k = \frac{N}{K \cdot N_k}`$ prevent majority categories (`Standard / Safe`) from dominating rarer Red classes.

#### B. Temperature-Scaled Softmax & Lexical Ambiguity Damping (Instant Mode)
Linear classifiers on small high-dimensional TF-IDF corpora exhibit compressed logit margins. Instant mode applies temperature scaling with base temperature $`T_0 = 0.36`$:

```math
P(y = k \mid \mathbf{x}) = \frac{\exp(z_k / T_{\text{eff}})}{\sum_{j=1}^{K} \exp(z_j / T_{\text{eff}})}
```

Crucially, to prevent overconfidence on syntactically hedged or dual-polarity clauses (e.g., *"residuals in unaided memory... subject to contextual interpretation"* or *"cached telemetry... unless Customer objects within ten days"*), `_predict_instant_probs()` computes an ambiguity hit count $`m \in \mathbb{Z}_{\ge 0}`$ against `AMBIGUITY_PATTERNS` and a mixed-polarity indicator $`\mathbb{I}_{\text{mix}} \in \{0, 1\}`$ (co-occurrence of strong risk terms like `unlimited`/`perpetual`/`indemnif` with carve-out/mitigating terms like `except`/`reasonable`/`archival`). When $`m > 0`$ or mixed signals appear, the effective temperature is smoothed upward:

```math
T_{\text{eff}} = T_0 \cdot \left(1 + 0.45 \cdot \min(m, 3) + 0.25 \cdot \mathbb{I}_{\text{mix}}\right)
```

Increasing $`T_{\text{eff}}`$ increases the Shannon entropy $`H(P) = -\sum_k p_k \ln p_k`$ of the predictive distribution. Additionally, if $`m \ge 1`$ and $`\max_k p_k \ge 0.84`$, the excess probability mass above $`0.76`$ is redistributed uniformly across the remaining $`K - 1`$ classes, ensuring genuinely ambiguous clauses fall below the default $`\tau = 0.85`$ automation threshold and route to the SME.

#### C. Deep Learning Mode: Fine-Tuning `Legal-BERT` + Post-Hoc Temperature Scaling
In `ml/train_model.py`, `nlpaueb/legal-bert-base-uncased` (12-layer Transformer encoder, 768 hidden dimension, pre-trained on 12 GB of English legal text) is attached to a $`K`$-way linear classification head over the `[CLS]` token representation $`\mathbf{h}_{\text{[CLS]}} \in \mathbb{R}^{768}`$:

```math
\mathbf{z} = \mathbf{W}_{\text{head}} \mathbf{h}_{\text{[CLS]}} + \mathbf{b}_{\text{head}}
```

Training minimizes **inverse-frequency weighted cross-entropy** using AdamW ($`\text{lr} = 2 \times 10^{-5}`$, weight decay $`= 0.01`$), cosine decay with 10% linear warmup, and gradient clipping ($`\|\nabla\|_2 \le 1.0`$). Checkpoint selection optimizes **validation Macro-F1** so minority high-risk clauses weigh equally with safe clauses.

Because deep neural networks are typically miscalibrated (overconfident even on out-of-distribution inputs; Guo et al., 2017), `fit_temperature_scaling()` freezes all network parameters after training and optimizes a single scalar temperature $`T^* \in [0.1, 5.0]`$ on held-out validation logits $`\mathbf{Z}_{\text{val}}`$ using L-BFGS-B to minimize **Negative Log-Likelihood (NLL)**:

```math
T^* = \arg\min_{T \in [0.1, 5.0]} \left[ -\frac{1}{|\mathcal{D}_{\text{val}}|} \sum_{i \in \mathcal{D}_{\text{val}}} \ln \frac{\exp(z_{i, y_i} / T)}{\sum_{k=1}^{K} \exp(z_{i, k} / T)} \right]
```

Calibration quality is measured on the test split via **Expected Calibration Error (ECE)** across $`B = 10`$ uniform probability bins $`B_b = \left(\frac{b-1}{B}, \frac{b}{B}\right]`$:

```math
\text{ECE} = \sum_{b=1}^{B} \frac{|B_b|}{n} \left| \text{acc}(B_b) - \text{conf}(B_b) \right|
```

where $`\text{acc}(B_b) = \frac{1}{|B_b|}\sum_{i \in B_b} \mathbb{I}[\hat{y}_i = y_i]`$ and $`\text{conf}(B_b) = \frac{1}{|B_b|}\sum_{i \in B_b} \hat{c}_i`$. The optimal $`T^*`$ is persisted in `ml/checkpoints/legalbert_clauseguard/temperature.json` and applied at inference time.

#### D. Selective Prediction & HITL Confidence Routing (Chow's Rejection Rule)
Let $`\hat{k} = \arg\max_{k \in \{1,\dots,K\}} \hat{p}_k`$ be the top predicted category with calibrated confidence $`\hat{c} = \hat{p}_{\hat{k}}`$, raw risk level $`r(\hat{k}) \in \{\text{Green}, \text{Red}\}`$, and user-configured confidence threshold $`\tau \in [0.50, 0.99]`$ (default $`\tau = 0.85`$). Following Chow's optimal selective classification rule with an abstention option:

```math
\hat{y}_{\text{routed}}(\mathbf{x}; \tau) = \begin{cases} r(\hat{k}) & \text{if } \hat{c} \ge \tau \quad (\text{auto-approved or auto-flagged}) \\ \text{Amber} & \text{if } \hat{c} < \tau \quad (\text{pending SME: escalate to Legal SME}) \end{cases}
```

Because raw calibrated probabilities and `raw_predicted_level` are persisted in SQLite (`clauses` table), adjusting the slider $`\tau`$ in the UI (`POST /api/contracts/{id}/threshold`) re-evaluates the threshold inequality in $`O(|C|)`$ time without re-running model inference, exposing the exact **Automation vs. Escalation trade-off curve**.

#### E. Evaluation Metrics (`GET /api/evaluation/metrics`)
All dashboard metrics are computed live from SQLite (`Clause` and `SMEReviewLog`):

**1. Automation Rate** (share of clauses resolved automatically via `auto_approved` or `auto_flagged` without SME intervention):

```math
\text{Automation Rate} = \frac{|\{\text{clause} : \text{status} \in \{\text{auto-approved}, \text{auto-flagged}\}\}|}{|\{\text{all clauses}\}|} \times 100\%
```

**2. AI vs. SME Agreement Rate** (mapping SME verdicts to ground-truth risk levels: `Approve (Safe)` → `Green`, `Request Redline` → `Amber`, `Reject (High Risk)` → `Red`):

```math
\text{Agreement Rate} = \frac{1}{|R|} \sum_{i \in R} \mathbb{I}\!\left[\hat{y}_{\text{routed}, i} = y_{\text{SME}, i}\right] \times 100\%
```

**3. 3×3 Confusion Matrix** over $`u, v \in \{\text{Green}, \text{Amber}, \text{Red}\}`$:

```math
M_{u,v} = \sum_{i \in R} \mathbb{I}\!\left[\hat{y}_{\text{routed}, i} = u \;\land\; y_{\text{SME}, i} = v\right]
```

#### F. User-Editable PlaybookRules, ExtractedFields & Anomaly Engine
1. **Dynamic `PlaybookRule` Table (`backend/models.py`, `/api/playbook`):** Moves risk policy out of static code into SQLite. Each rule stores `default_level` (`Green` | `Red`), `preferred_position`, `explanation`, `fallback_clause`, an optional numeric threshold `max_notice_days` (default `30` for `Auto-Renewal`), and optional custom `keywords`. At screening time, `DualModeInferenceEngine.predict_clause()` loads active `PlaybookRule` rows so policy edits take effect immediately without retraining.
2. **Structured `ExtractedField` Extraction (`backend/extractor.py`):** Extracts normalized spans (e.g., `Renewal Notice Window = 90` days, `Liability Cap`, `Governing Law`, `Confidentiality Survival`, `Payment Terms`, `Data & AI Training Rights`, `Indemnification Posture`) across single uploads or `.zip` / multi-file batches (`/api/portfolio/upload-zip`, `/api/portfolio/upload-batch`) for cross-contract filtering and CSV export.
3. **Portfolio `AnomalyFinding` Engine (`backend/anomaly.py`):** Evaluates four quantitative checks per contract:
   - *Playbook Breach:* Triggers when an extracted numeric parameter exceeds its `PlaybookRule` limit (e.g., `Renewal Notice Window` $`> \text{max\_notice\_days}`$).
   - *Missing Safeguard:* Flags agreements lacking expected protections (e.g., missing Governing Law or missing Vendor MSA Data Deletion obligation).
   - *Portfolio Deviation:* Compares high-risk clause occurrence against empirical non-Red clause share across previously screened contracts in SQLite.
   - *Numeric Outlier:* For any numeric extracted field with $`\ge 2`$ peer contracts in the portfolio, flags values whose relative deviation from the portfolio median $`M`$ exceeds $`75\%`$:

```math
\frac{\left|v - M_{\text{portfolio}}\right|}{M_{\text{portfolio}}} \ge 0.75
```

---

### 2.4 Methodological Scope & Known Limitations (For Academic Discussion)
1. **Baseline vs. Fine-Tuned Mode:** Instant Mode is intentionally an interpretable, zero-download CPU baseline trained on 71 curated examples plus regex ambiguity heuristics—suitable for immediate system demonstration, not large-scale generalization. Full semantic generalization across unseen phrasing requires running `ml/train_model.py` on the ContractNLI + CUAD splits.
2. **Single-Label Clause Assumption:** Each segmented clause receives a single dominant risk category (`Softmax` over $`K = 9`$ classes). Long compound paragraphs containing multiple distinct obligations (e.g., an indemnity combined with a liability cap in one unsplit paragraph) could alternatively be modeled via multi-label `Sigmoid` binary cross-entropy or sentence-level sliding windows.
3. **Contract-Type Conditioning:** While the UI captures `contract_type` (`Mutual NDA`, `One-Way NDA`, `Vendor MSA`), the current classifier conditions solely on clause text $`\mathbf{x}`$. Prepending contract metadata (e.g., `[MSA] <clause text>`) as a prompt token is a natural extension so asymmetric terms are weighted differently in One-Way vs. Mutual NDAs.
4. **Feedback Loop / Active Learning:** Currently, SME verdicts are logged to `SMEReviewLog` and exported as CSV for offline evaluation and retraining rather than triggering online gradient updates in production (avoiding catastrophic forgetting or unvetted drift without regression testing).
