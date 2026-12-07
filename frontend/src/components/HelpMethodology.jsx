import React, { useState } from 'react';
import { BookOpen, Cpu, HelpCircle, Terminal, ArrowRight, ShieldCheck } from 'lucide-react';

export default function HelpMethodology() {
  const [activeTab, setActiveTab] = useState('guide'); // 'guide' | 'methodology'

  return (
    <div className="space-y-6">
      {/* Header & Tabs */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              Help, User Guide & Model Methodology
            </h1>
            <p className="text-sm text-slate-500 mt-0.5">
              Operational playbook for Business Users & Legal SMEs, plus full ML calibration architecture.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setActiveTab('guide')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer transition-colors ${
                activeTab === 'guide'
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <BookOpen className="h-4 w-4" />
              Step-by-Step User Guide
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('methodology')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer transition-colors ${
                activeTab === 'methodology'
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <Cpu className="h-4 w-4" />
              How the Model Works & Training Pipeline
            </button>
          </div>
        </div>
      </div>

      {activeTab === 'guide' ? (
        <div className="space-y-6">
          {/* Visual HITL Workflow Diagram */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-base font-bold text-slate-900 mb-4">
              End-to-End Human-in-the-Loop (HITL) Workflow
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-5 gap-3 items-center">
              {[
                {
                  step: '1. Upload / Sample',
                  desc: 'Business User uploads PDF/DOCX, pastes text, or clicks a sample contract.',
                  tone: 'border-slate-200 bg-slate-50 text-slate-800',
                },
                {
                  step: '2. Clause Split & AI Score',
                  desc: 'Parser segments sections; calibrated classifier assigns category & confidence.',
                  tone: 'border-indigo-200 bg-indigo-50 text-indigo-900',
                },
                {
                  step: '3. Confidence Gate (85%)',
                  desc: 'High-confidence clauses route to Green/Red. Uncertain (<85%) route to Amber.',
                  tone: 'border-amber-200 bg-amber-50 text-amber-900',
                },
                {
                  step: '4. Legal SME Triage',
                  desc: 'SME inspects Amber/flagged clauses with context and submits Approve/Reject/Redline.',
                  tone: 'border-purple-200 bg-purple-50 text-purple-900',
                },
                {
                  step: '5. Live Audit & Export',
                  desc: 'Contract status updates immediately; Evaluation Dashboard & CSV log metrics.',
                  tone: 'border-emerald-200 bg-emerald-50 text-emerald-900',
                },
              ].map((node, idx) => (
                <div key={node.step} className="flex items-center gap-2">
                  <div className={`w-full rounded-xl border p-3.5 ${node.tone}`}>
                    <div className="text-xs font-bold mb-1">{node.step}</div>
                    <p className="text-[11px] leading-relaxed opacity-90">{node.desc}</p>
                  </div>
                  {idx < 4 && (
                    <ArrowRight className="hidden md:block h-4 w-4 text-slate-400 shrink-0" />
                  )}
                </div>
              ))}
            </div>
          </section>

          {/* Role A & Role B Guides */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
                Role A · Business User
              </div>
              <h3 className="text-lg font-bold text-slate-900">
                Screening Contracts & Exporting Redlines
              </h3>
              <ol className="list-decimal list-inside space-y-2 text-sm text-slate-700 leading-relaxed">
                <li>
                  Open the <strong>Contract Screener</strong> tab. Choose a Contract Type (
                  <code>Mutual NDA</code>, <code>One-Way NDA</code>, or <code>Vendor MSA</code>) and keep the
                  default <strong>85%</strong> Confidence Threshold (or adjust as desired).
                </li>
                <li>
                  Click any of the 3 <strong>One-Click Sample Contracts</strong> to test immediately, or
                  drag-and-drop a PDF/DOCX file.
                </li>
                <li>
                  Inspect the <strong>Split-Screen Triage View</strong>: click highlighted clauses on the left
                  to jump to their Risk Category, Confidence bar, Plain-English explanation, and Suggested
                  Fallback Clause on the right.
                </li>
                <li>
                  Amber clauses are queued for Legal SME automatically. Use the <strong>Flag</strong>{' '}
                  checkboxes on Red clauses and click <strong>Send Flagged Clauses to Legal SME</strong> to
                  request attorney sign-off.
                </li>
                <li>
                  Click <strong>Export MD</strong> or <strong>Export HTML</strong> to download a shareable
                  Redline Risk Report.
                </li>
              </ol>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800">
                Role B · Legal SME (Subject Matter Expert)
              </div>
              <h3 className="text-lg font-bold text-slate-900">
                Reviewing Escalated Clauses
              </h3>
              <ol className="list-decimal list-inside space-y-2 text-sm text-slate-700 leading-relaxed">
                <li>
                  Open the <strong>Legal SME Review Queue</strong> tab to view all pending{' '}
                  <strong>Amber</strong> (low-confidence) and business-flagged clauses.
                </li>
                <li>
                  Read the target clause alongside its <strong>Previous</strong> and{' '}
                  <strong>Following</strong> contract clauses so no legal context or carve-out is missed.
                </li>
                <li>
                  Examine the <strong>AI Top Predicted Risk Labels</strong> and calibrated probability
                  distribution to see why the model hesitated.
                </li>
                <li>
                  Select a verdict: <strong>Approve (Safe)</strong>, <strong>Reject (High Risk)</strong>, or{' '}
                  <strong>Request Redline</strong> (with optional edited fallback language) and enter brief
                  reasoning notes.
                </li>
                <li>
                  Click <strong>Submit SME Verdict & Update Contract</strong>. The Business User view updates
                  immediately and the review is recorded in the <strong>Evaluation Dashboard</strong>.
                </li>
              </ol>
            </section>
          </div>

          {/* FAQ */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
            <div className="flex items-center gap-2">
              <HelpCircle className="h-5 w-5 text-indigo-600" />
              <h2 className="text-base font-bold text-slate-900">Frequently Asked Questions</h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
              <div className="rounded-lg bg-slate-50 p-4 border border-slate-100">
                <p className="font-bold text-slate-900">Why do some clauses turn Amber?</p>
                <p className="text-slate-600 mt-1 text-xs leading-relaxed">
                  Any clause whose top calibrated probability falls below the Confidence Gate (default 85%)
                  is automatically flagged Amber instead of guessing Green or Red.
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-4 border border-slate-100">
                <p className="font-bold text-slate-900">Can I test without training Legal-BERT first?</p>
                <p className="text-slate-600 mt-1 text-xs leading-relaxed">
                  Yes! Instant Mode trains a calibrated hybrid TF-IDF + Logistic Regression model on
                  CUAD/ContractNLI clause patterns at startup in under 1 second.
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-4 border border-slate-100">
                <p className="font-bold text-slate-900">What happens when I move the threshold slider?</p>
                <p className="text-slate-600 mt-1 text-xs leading-relaxed">
                  Unresolved clauses dynamically re-route: raising the threshold (e.g., to 92%) escalates
                  more borderline clauses to Amber; lowering it increases automation rate.
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-4 border border-slate-100">
                <p className="font-bold text-slate-900">Where is data persisted?</p>
                <p className="text-slate-600 mt-1 text-xs leading-relaxed">
                  All contracts, clauses, SME verdicts, and evaluation metrics persist locally in SQLite (
                  <code>clauseguard.db</code>) with CSV export support.
                </p>
              </div>
            </div>
          </section>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Datasets */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
            <h2 className="text-base font-bold text-slate-900">
              1. Benchmark Datasets: ContractNLI & CUAD
            </h2>
            <p className="text-sm text-slate-600 leading-relaxed">
              ClauseGuard maps two foundational legal NLP benchmarks into a unified 9-category small-business
              risk taxonomy:
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-lg border border-slate-200 p-4 bg-slate-50/70">
                <h3 className="text-sm font-bold text-slate-900">ContractNLI (607 NDAs)</h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Span-level NDA corpus testing 17 legal hypotheses (e.g., confidential information
                  exclusions, compelled disclosure notice, residual knowledge, non-compete, surviving
                  obligations). Entailment/contradiction spans map directly to{' '}
                  <strong>Confidentiality Scope</strong>, <strong>Standard / Safe</strong>, and{' '}
                  <strong>IP/Data License</strong> risk checks.
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 p-4 bg-slate-50/70">
                <h3 className="text-sm font-bold text-slate-900">
                  CUAD (510 Contracts · 41 Clause Labels)
                </h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  Commercial contracts annotated by attorneys across 41 clause types.{' '}
                  <code>ml/dataset_prep.py</code> consolidates key risk drivers (e.g.,{' '}
                  <em>Uncapped Liability</em>, <em>Irrevocable or Perpetual License</em>,{' '}
                  <em>Renewal Term / Notice Period</em>, <em>Non-Compete</em>, <em>Indemnification</em>,{' '}
                  <em>IP Ownership Assignment</em>) into ClauseGuard&apos;s actionable Red/Green/Amber
                  categories.
                </p>
              </div>
            </div>
          </section>

          {/* Architecture & Temperature Scaling */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-slate-900">
              2. Model Architecture & Temperature Scaling Calibration
            </h2>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 text-sm text-slate-700">
              <div className="space-y-2">
                <h3 className="font-bold text-slate-900 flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-indigo-600" />
                  Why <code>nlpaueb/legal-bert-base-uncased</code>?
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  General-purpose BERT struggles with legalese (e.g., <em>&ldquo;notwithstanding anything to the
                  contrary&rdquo;</em>, <em>&ldquo;unaided memory&rdquo;</em>, <em>&ldquo;work made for hire&rdquo;</em>).
                  Legal-BERT is pre-trained on 12 GB of English legal text (contracts, legislation, court
                  cases), yielding far stronger representations for multi-class clause risk classification
                  with inverse-frequency class weighting.
                </p>
              </div>

              <div className="space-y-2">
                <h3 className="font-bold text-slate-900">Post-Hoc Temperature Scaling</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Deep neural classifiers are often overconfident on out-of-distribution text. After
                  fine-tuning, <code>ml/train_model.py</code> freezes weights and optimizes a single scalar
                  temperature parameter <code>T &gt; 0</code> on the held-out validation logits by minimizing
                  Negative Log-Likelihood (NLL):
                </p>
                <div className="rounded-lg bg-slate-900 text-slate-100 px-3.5 py-2.5 font-mono text-xs">
                  P_calibrated(y | x) = softmax(logits(x) / T)
                </div>
                <p className="text-[11px] text-slate-500">
                  Lower Expected Calibration Error (ECE) guarantees that an 85% confidence score genuinely
                  reflects ~85% empirical accuracy before trusting automated Green/Red triage.
                </p>
              </div>
            </div>
          </section>

          {/* HITL Confidence Routing Logic */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
            <h2 className="text-base font-bold text-slate-900">
              3. HITL Confidence Routing Logic (85% Gate)
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
                <div className="font-bold text-emerald-900 mb-1">
                  Confidence ≥ 85% & Safe Category → GREEN
                </div>
                <p className="text-emerald-800 leading-relaxed">
                  Clause is auto-approved with zero human latency, boosting the system&apos;s Automation Rate.
                </p>
              </div>
              <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-4">
                <div className="font-bold text-rose-900 mb-1">
                  Confidence ≥ 85% & Risky Category → RED
                </div>
                <p className="text-rose-800 leading-relaxed">
                  Clause is auto-flagged as High Risk with a Plain-English explanation and fallback clause;
                  user can optionally escalate to SME.
                </p>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
                <div className="font-bold text-amber-900 mb-1">
                  Confidence &lt; 85% (Any Category) → AMBER
                </div>
                <p className="text-amber-800 leading-relaxed">
                  Model abstains from an automated ruling and routes the clause + surrounding context to
                  the Legal SME Review Queue.
                </p>
              </div>
            </div>
          </section>

          {/* Exact Training Commands */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
            <div className="flex items-center gap-2">
              <Terminal className="h-5 w-5 text-indigo-600" />
              <h2 className="text-base font-bold text-slate-900">
                4. How to Run Full Legal-BERT Training (Local GPU or Google Colab)
              </h2>
            </div>
            <pre className="rounded-xl bg-slate-900 text-slate-100 p-4 text-xs overflow-x-auto leading-relaxed">
{`# 1. Install PyTorch, Hugging Face Transformers, and Datasets
pip install -r ml/requirements_ml.txt

# 2. Download & preprocess ContractNLI + CUAD splits
python -m ml.dataset_prep --source all --output_dir ml/data/processed --max_samples 2500

# 3. Fine-tune nlpaueb/legal-bert-base-uncased + Temperature Scaling calibration
python -m ml.train_model --epochs 4 --batch_size 16 --lr 2e-5 --output_dir ml/checkpoints/legalbert_clauseguard

# 4. Restart or switch mode in the top navbar to activate Legal-BERT weights
export CLAUSEGUARD_MODEL_MODE=legalbert
uvicorn backend.main:app --reload`}
            </pre>
          </section>
        </div>
      )}
    </div>
  );
}
