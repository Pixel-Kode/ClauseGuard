import React, { useEffect, useRef, useState } from 'react';
import {
  Upload,
  FileText,
  Sparkles,
  Send,
  Download,
  SlidersHorizontal,
  AlertCircle,
  CheckSquare,
  Square,
  ChevronRight,
  Copy,
  Check,
} from 'lucide-react';
import { api } from '../api';
import { ConfidenceBar, LEVEL_STYLES, RiskBadge, TriageStatusBadge } from './Badge';

export default function ContractScreener({
  activeContract,
  setActiveContract,
  onNavigate,
  onQueueChanged,
}) {
  const [samples, setSamples] = useState([]);
  const [inputMode, setInputMode] = useState('upload'); // 'upload' | 'paste'
  const [contractTitle, setContractTitle] = useState('');
  const [contractType, setContractType] = useState('Mutual NDA');
  const [thresholdPct, setThresholdPct] = useState(85);
  const [pastedText, setPastedText] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [selectedClauseId, setSelectedClauseId] = useState(null);
  const [flaggedIds, setFlaggedIds] = useState(new Set());
  const [copiedId, setCopiedId] = useState(null);

  const fileInputRef = useRef(null);
  const clauseCardRefs = useRef({});
  const leftClauseRefs = useRef({});

  useEffect(() => {
    api
      .getSamples()
      .then((res) => setSamples(res.samples || []))
      .catch(() => {});
  }, []);

  // Sync threshold slider & default selectable Red clauses when active contract loads
  useEffect(() => {
    if (!activeContract) return;
    setThresholdPct(Math.round((activeContract.confidence_threshold || 0.85) * 100));
    const autoSelectRed = new Set(
      (activeContract.clauses || [])
        .filter((c) => c.final_level === 'Red' && c.triage_status === 'auto_flagged')
        .map((c) => c.id)
    );
    setFlaggedIds(autoSelectRed);
    if (activeContract.clauses?.length) {
      setSelectedClauseId(activeContract.clauses[0].id);
    }
  }, [activeContract?.id]);

  const handleAnalyzeSample = async (sample) => {
    setError('');
    setNotice('');
    setLoading(true);
    try {
      const result = await api.analyzeText({
        title: sample.title,
        contract_type: sample.contract_type,
        text: sample.text,
        confidence_threshold: thresholdPct / 100,
      });
      setActiveContract(result);
      setContractType(sample.contract_type);
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyzePasted = async (e) => {
    e.preventDefault();
    if (pastedText.trim().length < 20) {
      setError('Please paste at least 20 characters of contract text.');
      return;
    }
    setError('');
    setNotice('');
    setLoading(true);
    try {
      const result = await api.analyzeText({
        title: contractTitle.trim() || `Pasted ${contractType}`,
        contract_type: contractType,
        text: pastedText,
        confidence_threshold: thresholdPct / 100,
      });
      setActiveContract(result);
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (file) => {
    if (!file) return;
    setError('');
    setNotice('');
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('title', contractTitle.trim() || file.name);
      formData.append('contract_type', contractType);
      formData.append('confidence_threshold', String(thresholdPct / 100));
      const result = await api.uploadContract(formData);
      setActiveContract(result);
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleThresholdCommit = async (newPct) => {
    if (!activeContract) return;
    try {
      const updated = await api.updateThreshold(activeContract.id, newPct / 100);
      setActiveContract(updated);
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleFlag = (clauseId) => {
    setFlaggedIds((prev) => {
      const next = new Set(prev);
      if (next.has(clauseId)) next.delete(clauseId);
      else next.add(clauseId);
      return next;
    });
  };

  const handleSendFlaggedToSme = async () => {
    if (!activeContract) return;
    const idsToSend = Array.from(flaggedIds);
    if (idsToSend.length === 0) {
      setNotice(
        'Low-confidence Amber clauses are already auto-queued for the Legal SME. Select any additional Red or Green clauses to escalate.'
      );
      return;
    }
    setLoading(true);
    setError('');
    try {
      const updated = await api.escalateClauses(idsToSend, 'manual_flag');
      setActiveContract(updated);
      setFlaggedIds(new Set());
      setNotice(`Escalated ${idsToSend.length} flagged clause(s) to the Legal SME Review Queue.`);
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const selectClause = (clauseId, sourcePane) => {
    setSelectedClauseId(clauseId);
    const targetRef =
      sourcePane === 'left' ? clauseCardRefs.current[clauseId] : leftClauseRefs.current[clauseId];
    targetRef?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };

  const copyFallback = (clause) => {
    navigator.clipboard?.writeText(clause.fallback_clause);
    setCopiedId(clause.id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const summary = activeContract?.summary;

  return (
    <div className="space-y-6">
      {/* Top Intake & Controls Card */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-4 border-b border-slate-100">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Contract Risk Screener</h1>
            <p className="text-sm text-slate-500 mt-0.5">
              Upload an NDA or Vendor MSA to classify clause risks and route uncertain clauses to a Legal SME.
            </p>
          </div>

          {/* Controls: Contract Type + Confidence Threshold */}
          <div className="flex flex-wrap items-center gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Contract Type
              </label>
              <select
                value={contractType}
                onChange={(e) => setContractType(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:outline-none"
              >
                <option value="Mutual NDA">Mutual NDA</option>
                <option value="One-Way NDA">One-Way NDA</option>
                <option value="Vendor MSA">Vendor MSA</option>
              </select>
            </div>

            <div className="min-w-[230px]">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-600 mb-1">
                <span className="inline-flex items-center gap-1">
                  <SlidersHorizontal className="h-3.5 w-3.5 text-indigo-600" />
                  HITL Confidence Gate
                </span>
                <span className="text-indigo-700 font-bold tabular-nums">{thresholdPct}%</span>
              </div>
              <input
                type="range"
                min={55}
                max={98}
                step={1}
                value={thresholdPct}
                onChange={(e) => setThresholdPct(Number(e.target.value))}
                onMouseUp={(e) => handleThresholdCommit(Number(e.currentTarget.value))}
                onTouchEnd={(e) => handleThresholdCommit(Number(e.currentTarget.value))}
                className="w-full accent-indigo-600 cursor-pointer"
              />
              <div className="flex justify-between text-[11px] text-slate-400">
                <span>More Automation (55%)</span>
                <span>Stricter SME Gate (98%)</span>
              </div>
            </div>
          </div>
        </div>

        {/* One-Click Sample Contracts */}
        <div className="py-4 border-b border-slate-100">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
            <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
            10-Second Demo: One-Click Sample Contracts
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {samples.map((sample) => (
              <button
                key={sample.id}
                type="button"
                disabled={loading}
                onClick={() => handleAnalyzeSample(sample)}
                className="group text-left rounded-lg border border-slate-200 bg-slate-50/70 hover:bg-indigo-50/60 hover:border-indigo-300 p-3 transition-all disabled:opacity-60 cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm text-slate-900 group-hover:text-indigo-700">
                    {sample.title}
                  </span>
                  <span className="shrink-0 rounded bg-white border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                    {sample.contract_type}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-1 line-clamp-2">{sample.description}</p>
              </button>
            ))}
          </div>
        </div>

        {/* Upload PDF/DOCX or Paste Raw Text */}
        <div className="pt-4">
          <div className="flex items-center gap-2 mb-3">
            <button
              type="button"
              onClick={() => setInputMode('upload')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                inputMode === 'upload'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              Upload PDF / DOCX
            </button>
            <button
              type="button"
              onClick={() => setInputMode('paste')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                inputMode === 'paste'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              Paste Contract Text
            </button>
            <input
              type="text"
              value={contractTitle}
              onChange={(e) => setContractTitle(e.target.value)}
              placeholder="Optional document title (e.g., Acme SaaS MSA)"
              className="ml-auto w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {inputMode === 'upload' ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                const dropped = e.dataTransfer.files?.[0];
                if (dropped) handleFileUpload(dropped);
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`rounded-xl border-2 border-dashed p-6 text-center cursor-pointer transition-colors ${
                dragActive
                  ? 'border-indigo-500 bg-indigo-50/50'
                  : 'border-slate-300 bg-slate-50/40 hover:border-indigo-400 hover:bg-slate-50'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt"
                className="hidden"
                onChange={(e) => handleFileUpload(e.target.files?.[0])}
              />
              <Upload className="mx-auto h-7 w-7 text-indigo-600 mb-2" />
              <p className="text-sm font-semibold text-slate-800">
                Drop your PDF, DOCX, or TXT contract here, or click to browse
              </p>
              <p className="text-xs text-slate-500 mt-1">
                Parsed locally via pypdf / python-docx · Zero external data retention
              </p>
            </div>
          ) : (
            <form onSubmit={handleAnalyzePasted} className="space-y-3">
              <textarea
                rows={5}
                value={pastedText}
                onChange={(e) => setPastedText(e.target.value)}
                placeholder="Paste NDA or Vendor Contract clauses here (numbered sections or paragraphs)..."
                className="w-full rounded-xl border border-slate-300 p-3 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={loading}
                  className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
                >
                  <FileText className="h-4 w-4" />
                  {loading ? 'Analyzing Clauses...' : 'Screen Pasted Contract'}
                </button>
              </div>
            </form>
          )}
        </div>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {notice && (
          <div className="mt-4 flex items-center justify-between gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2.5 text-sm text-indigo-900">
            <span>{notice}</span>
            <button
              type="button"
              onClick={() => onNavigate('/sme-queue')}
              className="inline-flex items-center gap-1 font-semibold text-indigo-700 hover:underline shrink-0 cursor-pointer"
            >
              Open SME Queue <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}
      </section>

      {/* Split-Screen Triage Results */}
      {activeContract && summary && (
        <section className="space-y-4">
          {/* Header + Export + Escalate Toolbar */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3.5 shadow-xs">
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-lg font-bold text-slate-900">{activeContract.title}</h2>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                  {activeContract.contract_type}
                </span>
                <span className="text-xs text-slate-500">
                  Threshold: {Math.round(activeContract.confidence_threshold * 100)}% · Engine:{' '}
                  {activeContract.inference_mode}
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleSendFlaggedToSme}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60 cursor-pointer"
              >
                <Send className="h-3.5 w-3.5" />
                Send Flagged Clauses to Legal SME ({flaggedIds.size})
              </button>
              <a
                href={api.getReportUrl(activeContract.id, 'md')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                Export MD
              </a>
              <a
                href={api.getReportUrl(activeContract.id, 'html')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                Export HTML
              </a>
            </div>
          </div>

          {/* 4 Summary Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Total Clauses
              </p>
              <p className="text-2xl font-bold text-slate-900 mt-1 tabular-nums">
                {summary.total_clauses}
              </p>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 shadow-xs">
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">
                Auto-Approved (Green)
              </p>
              <p className="text-2xl font-bold text-emerald-800 mt-1 tabular-nums">
                {summary.auto_approved_green}
              </p>
            </div>
            <div className="rounded-xl border border-rose-200 bg-rose-50/40 p-4 shadow-xs">
              <p className="text-xs font-semibold uppercase tracking-wider text-rose-700">
                High-Risk (Red)
              </p>
              <p className="text-2xl font-bold text-rose-800 mt-1 tabular-nums">
                {summary.high_risk_red}
              </p>
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4 shadow-xs">
              <p className="text-xs font-semibold uppercase tracking-wider text-amber-800">
                Escalated (Amber / SME)
              </p>
              <p className="text-2xl font-bold text-amber-900 mt-1 tabular-nums">
                {summary.escalated_amber}
              </p>
              <p className="text-[11px] text-amber-700 mt-0.5">
                {summary.pending_sme} pending · {summary.sme_resolved} resolved
              </p>
            </div>
          </div>

          {/* Extracted Key Fields (Kira-style) & Portfolio Anomaly Alerts (Luminance-style) */}
          {(activeContract.extracted_fields?.length > 0 || activeContract.anomalies?.length > 0) && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              {activeContract.extracted_fields?.length > 0 && (
                <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center justify-between mb-2.5">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                      Extracted Key Fields ({activeContract.extracted_fields.length})
                    </h3>
                    <span className="text-[11px] text-slate-400">Click field to jump to clause</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {activeContract.extracted_fields.map((field) => (
                      <button
                        key={field.id}
                        type="button"
                        onClick={() => field.clause_id && selectClause(field.clause_id, 'left')}
                        className="text-left rounded-lg border border-slate-200 bg-slate-50/70 hover:bg-indigo-50/60 hover:border-indigo-200 p-2.5 transition-colors cursor-pointer"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[11px] font-semibold text-slate-500">
                            {field.field_name}
                          </span>
                          <span className="text-[10px] font-semibold text-indigo-700 tabular-nums">
                            {Math.round(field.confidence * 100)}%
                          </span>
                        </div>
                        <div className="text-xs font-bold text-slate-900 mt-0.5">
                          {field.extracted_value}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {activeContract.anomalies?.length > 0 && (
                <div className="lg:col-span-5 rounded-xl border border-amber-200 bg-amber-50/40 p-4 shadow-xs">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-amber-900 mb-2.5">
                    Anomaly & Playbook Alerts ({activeContract.anomalies.length})
                  </h3>
                  <div className="space-y-2 max-h-56 overflow-y-auto">
                    {activeContract.anomalies.map((anom) => (
                      <div
                        key={anom.id}
                        onClick={() => anom.clause_id && selectClause(anom.clause_id, 'left')}
                        className={`rounded-lg border p-2.5 text-xs ${
                          anom.clause_id ? 'cursor-pointer' : ''
                        } ${
                          anom.severity === 'High'
                            ? 'border-rose-200 bg-white'
                            : 'border-amber-200 bg-white'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-slate-900">{anom.title}</span>
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                              anom.severity === 'High'
                                ? 'bg-rose-100 text-rose-800'
                                : 'bg-amber-100 text-amber-900'
                            }`}
                          >
                            {anom.anomaly_type}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-600 mt-0.5">{anom.description}</p>
                        {anom.baseline_stat && (
                          <p className="text-[10px] text-slate-400 mt-1">{anom.baseline_stat}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Split-Screen Triage View */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            {/* Left Pane: Full Contract Text with Clickable Highlights */}
            <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden lg:sticky lg:top-20">
              <div className="border-b border-slate-100 bg-slate-50 px-4 py-3 flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-800">
                  Contract Document View
                </h3>
                <span className="text-[11px] text-slate-500">Click any clause to inspect</span>
              </div>
              <div className="p-4 space-y-3 max-h-[72vh] overflow-y-auto">
                {activeContract.clauses.map((clause) => {
                  const style = LEVEL_STYLES[clause.final_level] || LEVEL_STYLES.Amber;
                  const isActive = selectedClauseId === clause.id;
                  return (
                    <div
                      key={clause.id}
                      ref={(el) => {
                        leftClauseRefs.current[clause.id] = el;
                      }}
                      onClick={() => selectClause(clause.id, 'left')}
                      className={`cursor-pointer rounded-r-lg p-3 transition-all text-sm leading-relaxed text-slate-800 ${
                        isActive ? style.highlightActive : style.highlight
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="text-xs font-bold text-slate-700">
                          §{clause.clause_index + 1} · {clause.heading}
                        </span>
                        <RiskBadge level={clause.final_level} compact />
                      </div>
                      <p className="whitespace-pre-line text-[13px] text-slate-700">{clause.text}</p>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Right Pane: Clause-by-Clause Triage Breakdown */}
            <div className="lg:col-span-7 space-y-3">
              {activeContract.clauses.map((clause) => {
                const isSelected = selectedClauseId === clause.id;
                const isFlagged = flaggedIds.has(clause.id);
                const canManualFlag =
                  clause.triage_status !== 'pending_sme' && clause.triage_status !== 'sme_resolved';

                return (
                  <div
                    key={clause.id}
                    ref={(el) => {
                      clauseCardRefs.current[clause.id] = el;
                    }}
                    onClick={() => selectClause(clause.id, 'right')}
                    className={`rounded-xl border bg-white p-4 shadow-xs transition-all ${
                      isSelected
                        ? 'border-indigo-400 ring-2 ring-indigo-100'
                        : 'border-slate-200 hover:border-slate-300'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-xs font-bold text-slate-400">
                            CLAUSE {clause.clause_index + 1}
                          </span>
                          <h4 className="text-sm font-bold text-slate-900">
                            {clause.risk_category}
                          </h4>
                          <RiskBadge level={clause.final_level} />
                        </div>
                        <p className="text-xs text-slate-500 mt-0.5">{clause.heading}</p>
                      </div>

                      <div className="flex items-center gap-2">
                        <TriageStatusBadge
                          status={clause.triage_status}
                          smeVerdict={clause.sme_verdict}
                        />
                        {canManualFlag && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              toggleFlag(clause.id);
                            }}
                            title="Select clause to send to Legal SME"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
                          >
                            {isFlagged ? (
                              <CheckSquare className="h-3.5 w-3.5 text-amber-600" />
                            ) : (
                              <Square className="h-3.5 w-3.5 text-slate-400" />
                            )}
                            Flag
                          </button>
                        )}
                      </div>
                    </div>

                    <ConfidenceBar
                      confidence={clause.confidence}
                      threshold={activeContract.confidence_threshold}
                      level={clause.predicted_level}
                    />

                    <div className="mt-3 space-y-2.5 text-xs">
                      <div className="rounded-lg bg-slate-50 p-2.5 border border-slate-100">
                        <span className="font-semibold text-slate-700">Plain-English Risk Explanation: </span>
                        <span className="text-slate-600">{clause.explanation}</span>
                      </div>

                      <div className="rounded-lg bg-indigo-50/40 p-2.5 border border-indigo-100">
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-semibold text-indigo-900">
                            Suggested Fallback Clause
                          </span>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              copyFallback(clause);
                            }}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-700 hover:underline cursor-pointer"
                          >
                            {copiedId === clause.id ? (
                              <>
                                <Check className="h-3 w-3" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" /> Copy
                              </>
                            )}
                          </button>
                        </div>
                        <p className="text-slate-700 leading-relaxed">{clause.fallback_clause}</p>
                      </div>

                      {clause.triage_status === 'sme_resolved' && (
                        <div className="rounded-lg bg-indigo-50 border border-indigo-200 p-2.5">
                          <p className="font-semibold text-indigo-900">
                            Legal SME Resolution: {clause.sme_verdict}
                          </p>
                          {clause.sme_notes && (
                            <p className="text-indigo-800 mt-0.5">{clause.sme_notes}</p>
                          )}
                          {clause.sme_redline_text && (
                            <p className="text-indigo-900 mt-1 font-mono text-[11px] bg-white/80 p-2 rounded border border-indigo-100">
                              Redline: {clause.sme_redline_text}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
