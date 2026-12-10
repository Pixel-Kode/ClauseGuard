import React, { useEffect, useState } from 'react';
import { Scale, CheckCircle2, ShieldAlert, Edit3, RefreshCw, Inbox } from 'lucide-react';
import { api } from '../api';
import { RiskBadge } from './Badge';

export default function SmeQueue({ onReviewSubmitted }) {
  const [statusFilter, setStatusFilter] = useState('pending');
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [drafts, setDrafts] = useState({});
  const [submittingId, setSubmittingId] = useState(null);

  const loadQueue = async (filter = statusFilter) => {
    setLoading(true);
    setError('');
    try {
      const data = await api.getSmeQueue(filter);
      setItems(data);
      setDrafts((prev) => {
        const next = { ...prev };
        for (const item of data) {
          if (!next[item.clause.id]) {
            next[item.clause.id] = {
              verdict: 'Request Redline',
              notes: '',
              redline_text: item.clause.fallback_clause || '',
            };
          }
        }
        return next;
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue(statusFilter);
  }, [statusFilter]);

  const updateDraft = (clauseId, field, value) => {
    setDrafts((prev) => ({
      ...prev,
      [clauseId]: {
        ...(prev[clauseId] || { verdict: 'Request Redline', notes: '', redline_text: '' }),
        [field]: value,
      },
    }));
  };

  const handleSubmit = async (clauseId) => {
    const draft = drafts[clauseId];
    if (!draft) return;
    setSubmittingId(clauseId);
    setError('');
    try {
      await api.submitSmeReview(clauseId, {
        verdict: draft.verdict,
        notes: draft.notes || 'Reviewed by Legal SME.',
        redline_text: draft.verdict === 'Request Redline' ? draft.redline_text : null,
      });
      await loadQueue(statusFilter);
      onReviewSubmitted?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmittingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <Scale className="h-5 w-5 text-indigo-600" />
            <h1 className="text-xl font-bold text-slate-900">Approval & Legal SME Review Queue</h1>
          </div>
          <p className="text-sm text-slate-500 mt-0.5">
            Inspect low-confidence (Amber), anomaly-flagged, and user-escalated clauses, verify extracted fields, and submit authoritative verdicts.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {['pending', 'resolved', 'all'].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold capitalize cursor-pointer transition-colors ${
                statusFilter === tab
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {tab === 'pending' ? 'Pending Review' : tab === 'resolved' ? 'Resolved' : 'All'}
            </button>
          ))}
          <button
            type="button"
            onClick={() => loadQueue(statusFilter)}
            className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 cursor-pointer"
            title="Refresh queue"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {!loading && items.length === 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center shadow-xs">
          <Inbox className="mx-auto h-10 w-10 text-slate-300 mb-3" />
          <h3 className="text-base font-semibold text-slate-800">
            No {statusFilter === 'pending' ? 'pending' : ''} escalated clauses in the queue
          </h3>
          <p className="text-sm text-slate-500 mt-1 max-w-md mx-auto">
            Screen a sample contract in the Contract Screener (e.g., Sample 1 or Sample 3) or flag clauses manually to route them here.
          </p>
        </div>
      )}

      <div className="space-y-5">
        {items.map((item) => {
          const { clause } = item;
          const draft = drafts[clause.id] || {
            verdict: 'Request Redline',
            notes: '',
            redline_text: clause.fallback_clause || '',
          };
          const isResolved = clause.triage_status === 'sme_resolved';

          return (
            <div
              key={clause.id}
              className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden"
            >
              {/* Card Header */}
              <div className="border-b border-slate-100 bg-slate-50/70 px-5 py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-bold text-sm text-slate-900">{item.contract_title}</span>
                    <span className="rounded bg-white border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      {item.contract_type}
                    </span>
                    <span className="text-xs text-slate-500">
                      §{clause.clause_index + 1} · {clause.heading}
                    </span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-medium text-slate-500">
                    Escalation:{' '}
                    <strong className="text-slate-700">
                      {clause.escalation_reason === 'manual_flag'
                        ? 'Business User Flagged'
                        : `Low AI Confidence (< ${Math.round(item.confidence_threshold * 100)}%)`}
                    </strong>
                  </span>
                  <RiskBadge level={clause.final_level} />
                </div>
              </div>

              <div className="p-5 grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Left 7 Cols: Surrounding Context + Target Clause + Top AI Labels */}
                <div className="lg:col-span-7 space-y-4">
                  {item.previous_clause_text && (
                    <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                        Previous Context (§{clause.clause_index})
                      </p>
                      <p className="text-xs text-slate-600 line-clamp-3">
                        {item.previous_clause_text}
                      </p>
                    </div>
                  )}

                  <div className="rounded-lg border-2 border-amber-300 bg-amber-50/40 p-4">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-amber-800 mb-1.5">
                      Target Clause Under Review (§{clause.clause_index + 1})
                    </p>
                    <p className="text-sm text-slate-900 leading-relaxed whitespace-pre-line">
                      {clause.text}
                    </p>
                  </div>

                  {item.next_clause_text && (
                    <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                        Following Context (§{clause.clause_index + 2})
                      </p>
                      <p className="text-xs text-slate-600 line-clamp-3">
                        {item.next_clause_text}
                      </p>
                    </div>
                  )}

                  {/* AI Top Predicted Labels */}
                  <div className="rounded-lg border border-slate-200 p-3.5 bg-white">
                    <p className="text-xs font-bold text-slate-700 mb-2">
                      AI Top Predicted Risk Labels & Calibrated Probabilities
                    </p>
                    <div className="space-y-2">
                      {(clause.top_predictions || []).map((pred, idx) => (
                        <div key={idx} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-medium text-slate-800">
                              {pred.category}{' '}
                              <span className="text-slate-400">({pred.risk_level})</span>
                            </span>
                            <span className="font-semibold tabular-nums text-slate-700">
                              {(pred.probability * 100).toFixed(1)}%
                            </span>
                          </div>
                          <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                            <div
                              className={`h-full rounded-full ${
                                pred.risk_level === 'Red' ? 'bg-rose-500' : 'bg-emerald-500'
                              }`}
                              style={{ width: `${Math.min(100, pred.probability * 100)}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Clause-Linked Anomalies & Extracted Fields */}
                  {(item.clause_anomalies?.length > 0 || item.clause_extracted_fields?.length > 0) && (
                    <div className="rounded-lg border border-slate-200 p-3.5 bg-slate-50/70 space-y-2.5">
                      {item.clause_anomalies?.map((anom) => (
                        <div key={anom.id} className="rounded border border-rose-200 bg-rose-50/60 p-2 text-xs">
                          <span className="font-bold text-rose-900">[{anom.anomaly_type}] {anom.title}: </span>
                          <span className="text-rose-800">{anom.description}</span>
                        </div>
                      ))}
                      {item.clause_extracted_fields?.map((f) => (
                        <div
                          key={f.id}
                          className="flex items-center justify-between gap-2 rounded border border-slate-200 bg-white p-2 text-xs"
                        >
                          <div>
                            <span className="font-semibold text-slate-600">{f.field_name}: </span>
                            <span className="font-bold text-slate-900">{f.extracted_value}</span>
                          </div>
                          {f.verified_by_sme ? (
                            <span className="text-[11px] font-semibold text-emerald-700">Verified</span>
                          ) : (
                            <button
                              type="button"
                              onClick={async () => {
                                await api.verifyExtractedField(f.id);
                                await loadQueue(statusFilter);
                              }}
                              className="rounded bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 cursor-pointer"
                            >
                              Verify Span
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Right 5 Cols: SME Decision Panel */}
                <div className="lg:col-span-5">
                  {isResolved ? (
                    <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 space-y-2">
                      <span className="text-xs font-bold uppercase tracking-wider text-indigo-700">
                        Submitted SME Verdict
                      </span>
                      <p className="text-base font-bold text-indigo-950">{clause.sme_verdict}</p>
                      <p className="text-sm text-slate-700">{clause.sme_notes || 'No notes provided.'}</p>
                      {clause.sme_redline_text && (
                        <div className="rounded-lg bg-white p-3 border border-indigo-100 text-xs font-mono text-slate-700">
                          {clause.sme_redline_text}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-4">
                      <div>
                        <p className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-2">
                          Legal SME Decision
                        </p>
                        <div className="grid grid-cols-1 gap-2">
                          {[
                            {
                              value: 'Approve (Safe)',
                              icon: CheckCircle2,
                              desc: 'Clause is acceptable; resolve as Green.',
                              activeCls: 'border-emerald-500 bg-emerald-50 text-emerald-900',
                            },
                            {
                              value: 'Reject (High Risk)',
                              icon: ShieldAlert,
                              desc: 'Unacceptable exposure; resolve as Red.',
                              activeCls: 'border-rose-500 bg-rose-50 text-rose-900',
                            },
                            {
                              value: 'Request Redline',
                              icon: Edit3,
                              desc: 'Requires negotiation / fallback wording.',
                              activeCls: 'border-amber-500 bg-amber-50 text-amber-900',
                            },
                          ].map((opt) => {
                            const Icon = opt.icon;
                            const selected = draft.verdict === opt.value;
                            return (
                              <button
                                key={opt.value}
                                type="button"
                                onClick={() => updateDraft(clause.id, 'verdict', opt.value)}
                                className={`flex items-start gap-2.5 rounded-lg border p-2.5 text-left transition-all cursor-pointer ${
                                  selected
                                    ? opt.activeCls
                                    : 'border-slate-200 bg-white hover:bg-slate-50 text-slate-700'
                                }`}
                              >
                                <Icon className="h-4 w-4 mt-0.5 shrink-0" />
                                <div>
                                  <div className="text-xs font-bold">{opt.value}</div>
                                  <div className="text-[11px] opacity-80">{opt.desc}</div>
                                </div>
                              </button>
                            );
                          })}
                        </div>
                      </div>

                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Expert Reasoning Notes
                        </label>
                        <textarea
                          rows={3}
                          value={draft.notes}
                          onChange={(e) => updateDraft(clause.id, 'notes', e.target.value)}
                          placeholder="Explain legal rationale for audit log & business user..."
                          className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none"
                        />
                      </div>

                      {draft.verdict === 'Request Redline' && (
                        <div>
                          <label className="block text-xs font-semibold text-slate-700 mb-1">
                            Recommended Redline / Fallback Text
                          </label>
                          <textarea
                            rows={3}
                            value={draft.redline_text}
                            onChange={(e) => updateDraft(clause.id, 'redline_text', e.target.value)}
                            className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none"
                          />
                        </div>
                      )}

                      <button
                        type="button"
                        disabled={submittingId === clause.id}
                        onClick={() => handleSubmit(clause.id)}
                        className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
                      >
                        {submittingId === clause.id
                          ? 'Submitting Verdict...'
                          : 'Submit SME Verdict & Update Contract'}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
