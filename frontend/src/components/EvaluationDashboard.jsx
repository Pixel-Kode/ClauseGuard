import React, { useEffect, useState } from 'react';
import { BarChart3, Download, RefreshCw, CheckCircle2, Cpu, Users } from 'lucide-react';
import { api } from '../api';
import { RiskBadge } from './Badge';

export default function EvaluationDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadMetrics = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getEvaluationMetrics();
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMetrics();
  }, []);

  if (loading && !data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Loading live HITL evaluation metrics...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800">
        {error}
      </div>
    );
  }

  const { kpis, confusion_matrix, category_breakdown, recent_logs } = data;
  const maxCategoryCount = Math.max(
    1,
    ...(category_breakdown || []).map((c) => c.total_escalations)
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-indigo-600" />
            <h1 className="text-xl font-bold text-slate-900">
              Evaluation & HITL Metrics Dashboard
            </h1>
          </div>
          <p className="text-sm text-slate-500 mt-0.5">
            Live SQLite telemetry measuring Automation Rate, AI vs. Legal SME Agreement, and Clause Escalation Trends.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadMetrics}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <a
            href={api.getEvaluationCsvUrl()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" />
            Export Evaluation Log (CSV)
          </a>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Automation Rate
            </span>
            <Cpu className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-2 tabular-nums">
            {kpis.automation_rate}%
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {kpis.auto_resolved_clauses} of {kpis.total_clauses_screened} clauses resolved without SME
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              AI vs. SME Agreement
            </span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="text-3xl font-bold text-emerald-700 mt-2 tabular-nums">
            {kpis.ai_sme_agreement_rate}%
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Exact level alignment across {kpis.total_sme_reviews} reviewed clauses
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total SME Reviews Logged
            </span>
            <Users className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="text-3xl font-bold text-slate-900 mt-2 tabular-nums">
            {kpis.total_sme_reviews}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {kpis.pending_sme_count} clause(s) currently awaiting SME review
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Mean Escalated Confidence
            </span>
            <BarChart3 className="h-4 w-4 text-amber-600" />
          </div>
          <p className="text-3xl font-bold text-amber-700 mt-2 tabular-nums">
            {kpis.mean_escalated_confidence}%
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Average calibrated score on escalated clauses
          </p>
        </div>
      </div>

      {/* Confusion Matrix + Category Escalation Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Confusion Matrix */}
        <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="text-base font-bold text-slate-900">
            Confusion Matrix (AI Prediction vs. SME Ground Truth)
          </h2>
          <p className="text-xs text-slate-500 mt-0.5 mb-4">
            Rows = AI routed prediction · Columns = Legal SME authoritative verdict
          </p>

          <div className="overflow-x-auto">
            <table className="w-full text-center border-collapse text-xs">
              <thead>
                <tr>
                  <th className="p-2 text-left text-slate-500 font-semibold border-b border-slate-200">
                    AI \ SME
                  </th>
                  {confusion_matrix.labels.map((col) => (
                    <th
                      key={col}
                      className="p-2 font-bold text-slate-700 border-b border-slate-200"
                    >
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {confusion_matrix.labels.map((rowLabel) => (
                  <tr key={rowLabel} className="border-b border-slate-100 last:border-0">
                    <td className="p-2.5 text-left font-bold text-slate-800">{rowLabel}</td>
                    {confusion_matrix.labels.map((colLabel) => {
                      const val = confusion_matrix.matrix?.[rowLabel]?.[colLabel] ?? 0;
                      const isDiag = rowLabel === colLabel;
                      return (
                        <td key={colLabel} className="p-2">
                          <div
                            className={`rounded-lg py-2.5 font-bold tabular-nums ${
                              isDiag
                                ? 'bg-indigo-50 text-indigo-800 border border-indigo-200'
                                : val > 0
                                ? 'bg-amber-50/70 text-amber-900 border border-amber-200'
                                : 'bg-slate-50 text-slate-400'
                            }`}
                          >
                            {val}
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-slate-400 mt-3">
            Note: Green = Approve (Safe), Amber = Request Redline / Uncertain, Red = Reject (High Risk).
          </p>
        </div>

        {/* Escalation Breakdown by Clause Category */}
        <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Escalation Breakdown by Clause Category
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Distribution of SME outcomes across clause categories
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px] font-medium text-slate-600">
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-xs bg-emerald-500" /> Approved
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-xs bg-amber-500" /> Redline
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-xs bg-rose-500" /> Rejected
              </span>
            </div>
          </div>

          <div className="space-y-3">
            {category_breakdown.map((item) => {
              const total = item.total_escalations;
              const widthPct = (total / maxCategoryCount) * 100;
              return (
                <div key={item.category} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-800">{item.category}</span>
                    <span className="text-slate-500 tabular-nums">
                      {total} review{total === 1 ? '' : 's'}
                    </span>
                  </div>
                  <div className="h-3 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full flex rounded-full overflow-hidden"
                      style={{ width: `${Math.max(6, widthPct)}%` }}
                    >
                      {item.approved_safe > 0 && (
                        <div
                          className="bg-emerald-500 h-full"
                          style={{ width: `${(item.approved_safe / total) * 100}%` }}
                          title={`Approved: ${item.approved_safe}`}
                        />
                      )}
                      {item.requested_redline > 0 && (
                        <div
                          className="bg-amber-500 h-full"
                          style={{ width: `${(item.requested_redline / total) * 100}%` }}
                          title={`Requested Redline: ${item.requested_redline}`}
                        />
                      )}
                      {item.rejected_high_risk > 0 && (
                        <div
                          className="bg-rose-500 h-full"
                          style={{ width: `${(item.rejected_high_risk / total) * 100}%` }}
                          title={`Rejected: ${item.rejected_high_risk}`}
                        />
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Audit & Evaluation Log Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-3.5 flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900">
            Historical & Live SME Evaluation Log ({recent_logs.length})
          </h2>
          <span className="text-xs text-slate-500">Newest reviews appear first</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-50 text-slate-600 border-b border-slate-200">
                <th className="py-2.5 px-4 font-semibold">Contract</th>
                <th className="py-2.5 px-4 font-semibold">Category</th>
                <th className="py-2.5 px-4 font-semibold">AI Prediction</th>
                <th className="py-2.5 px-4 font-semibold">Confidence</th>
                <th className="py-2.5 px-4 font-semibold">SME Verdict</th>
                <th className="py-2.5 px-4 font-semibold">Agreement</th>
                <th className="py-2.5 px-4 font-semibold">SME Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recent_logs.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50/70">
                  <td className="py-2.5 px-4 font-medium text-slate-900">
                    <div>{row.contract_title}</div>
                    <div className="text-[11px] text-slate-400">{row.contract_type}</div>
                  </td>
                  <td className="py-2.5 px-4 text-slate-700">{row.clause_category}</td>
                  <td className="py-2.5 px-4">
                    <RiskBadge level={row.ai_predicted_level} compact />
                  </td>
                  <td className="py-2.5 px-4 tabular-nums font-semibold text-slate-700">
                    {(row.ai_confidence * 100).toFixed(1)}%
                  </td>
                  <td className="py-2.5 px-4">
                    <div className="flex items-center gap-1.5">
                      <RiskBadge level={row.sme_ground_truth_level} compact />
                      <span className="text-slate-700 font-medium">{row.sme_verdict}</span>
                    </div>
                  </td>
                  <td className="py-2.5 px-4">
                    {row.agreed_with_ai ? (
                      <span className="inline-flex rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-semibold text-emerald-700">
                        Match
                      </span>
                    ) : (
                      <span className="inline-flex rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 font-semibold text-amber-800">
                        Override
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-4 text-slate-600 max-w-xs truncate" title={row.sme_notes}>
                    {row.sme_notes || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
