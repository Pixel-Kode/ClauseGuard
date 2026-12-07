import React from 'react';
import { CheckCircle2, AlertTriangle, ShieldAlert, Clock } from 'lucide-react';

export const LEVEL_STYLES = {
  Green: {
    badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    highlight: 'bg-emerald-50/70 border-l-4 border-emerald-500 hover:bg-emerald-50',
    highlightActive: 'bg-emerald-100/80 border-l-4 border-emerald-600 ring-2 ring-emerald-400',
    bar: 'bg-emerald-500',
    label: 'Low Risk / Safe',
  },
  Red: {
    badge: 'bg-rose-50 text-rose-700 border-rose-200',
    highlight: 'bg-rose-50/75 border-l-4 border-rose-500 hover:bg-rose-50',
    highlightActive: 'bg-rose-100/85 border-l-4 border-rose-600 ring-2 ring-rose-400',
    bar: 'bg-rose-500',
    label: 'High Risk',
  },
  Amber: {
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    highlight: 'bg-amber-50/80 border-l-4 border-amber-500 hover:bg-amber-50',
    highlightActive: 'bg-amber-100/90 border-l-4 border-amber-600 ring-2 ring-amber-400',
    bar: 'bg-amber-500',
    label: 'Needs SME Review',
  },
};

export function RiskBadge({ level, compact = false }) {
  const style = LEVEL_STYLES[level] || LEVEL_STYLES.Amber;
  const Icon =
    level === 'Green' ? CheckCircle2 : level === 'Red' ? ShieldAlert : AlertTriangle;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.badge}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{compact ? level : `${level} · ${style.label}`}</span>
    </span>
  );
}

export function TriageStatusBadge({ status, smeVerdict }) {
  if (status === 'sme_resolved') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
        <CheckCircle2 className="h-3 w-3" />
        SME: {smeVerdict}
      </span>
    );
  }
  if (status === 'pending_sme') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
        <Clock className="h-3 w-3" />
        In SME Queue
      </span>
    );
  }
  if (status === 'auto_flagged') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-xs font-medium text-rose-700">
        Auto-Flagged
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
      Auto-Approved
    </span>
  );
}

export function ConfidenceBar({ confidence, threshold = 0.85, level }) {
  const pct = Math.round(confidence * 1000) / 10;
  const threshPct = Math.round(threshold * 100);
  const style = LEVEL_STYLES[level] || LEVEL_STYLES.Amber;

  return (
    <div className="w-full">
      <div className="flex items-center justify-between text-xs mb-1">
        <span className="text-slate-500 font-medium">Calibrated Confidence</span>
        <span className="font-semibold text-slate-800 tabular-nums">{pct.toFixed(1)}%</span>
      </div>
      <div className="relative h-2 w-full rounded-full bg-slate-100 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-300 ${style.bar}`}
          style={{ width: `${Math.min(100, Math.max(2, pct))}%` }}
        />
        <div
          title={`Threshold: ${threshPct}%`}
          className="absolute top-0 bottom-0 w-0.5 bg-slate-700/70"
          style={{ left: `${threshPct}%` }}
        />
      </div>
    </div>
  );
}
