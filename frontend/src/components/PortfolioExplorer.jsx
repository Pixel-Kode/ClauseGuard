import React, { useEffect, useRef, useState } from 'react';
import {
  FolderArchive,
  Upload,
  Download,
  AlertTriangle,
  Sparkles,
  ExternalLink,
  Search,
  Table2,
} from 'lucide-react';
import { api } from '../api';

const KEY_COLUMNS = [
  'Governing Law',
  'Liability Cap',
  'Renewal Notice Window',
  'Confidentiality Survival',
  'Data & AI Training Rights',
  'Indemnification Posture',
];

export default function PortfolioExplorer({ onOpenContract, onQueueChanged }) {
  const [portfolio, setPortfolio] = useState(null);
  const [contractType, setContractType] = useState('Vendor MSA');
  const [thresholdPct, setThresholdPct] = useState(85);
  const [searchTerm, setSearchTerm] = useState('');
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [batchSummary, setBatchSummary] = useState(null);
  const [error, setError] = useState('');

  const zipInputRef = useRef(null);
  const multiInputRef = useRef(null);

  const loadPortfolio = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.getPortfolio();
      setPortfolio(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPortfolio();
  }, []);

  const handleZipUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    setError('');
    setBatchSummary(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('contract_type', contractType);
      fd.append('confidence_threshold', String(thresholdPct / 100));
      const res = await api.uploadPortfolioZip(fd);
      setBatchSummary(res);
      await loadPortfolio();
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleBatchUpload = async (fileList) => {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setError('');
    setBatchSummary(null);
    try {
      const fd = new FormData();
      for (const f of fileList) {
        fd.append('files', f);
      }
      fd.append('contract_type', contractType);
      fd.append('confidence_threshold', String(thresholdPct / 100));
      const res = await api.uploadPortfolioBatch(fd);
      setBatchSummary(res);
      await loadPortfolio();
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleLoadDemo = async () => {
    setUploading(true);
    setError('');
    try {
      await api.loadDemoPortfolio();
      await loadPortfolio();
      onQueueChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const filteredContracts = (portfolio?.contracts || []).filter((c) => {
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    const fieldsText = Object.values(c.field_map || {}).join(' ').toLowerCase();
    return (
      c.title.toLowerCase().includes(q) ||
      c.contract_type.toLowerCase().includes(q) ||
      fieldsText.includes(q)
    );
  });

  return (
    <div className="space-y-6">
      {/* Header + Bulk Upload Controls */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <FolderArchive className="h-5 w-5 text-indigo-600" />
              <h1 className="text-xl font-bold text-slate-900">
                Portfolio Explorer, Batch ZIP & Anomaly Engine
              </h1>
            </div>
            <p className="text-sm text-slate-500 mt-0.5">
              Upload a ZIP archive or batch of contracts to extract structured fields and detect portfolio anomalies.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={uploading}
              onClick={handleLoadDemo}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Load 3-Contract Demo Portfolio
            </button>
            <a
              href={api.getPortfolioCsvUrl()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              Export Extracted Fields (CSV)
            </a>
          </div>
        </div>

        {/* Batch Upload Bar */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
          <div className="lg:col-span-3">
            <label className="block text-xs font-semibold text-slate-600 mb-1">Batch Contract Type</label>
            <select
              value={contractType}
              onChange={(e) => setContractType(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium bg-white"
            >
              <option value="Vendor MSA">Vendor MSA</option>
              <option value="Mutual NDA">Mutual NDA</option>
              <option value="One-Way NDA">One-Way NDA</option>
            </select>
          </div>

          <div className="lg:col-span-3">
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Confidence Gate: {thresholdPct}%
            </label>
            <input
              type="range"
              min={55}
              max={98}
              value={thresholdPct}
              onChange={(e) => setThresholdPct(Number(e.target.value))}
              className="w-full accent-indigo-600"
            />
          </div>

          <div className="lg:col-span-6 flex flex-wrap gap-3">
            <input
              ref={zipInputRef}
              type="file"
              accept=".zip"
              className="hidden"
              onChange={(e) => handleZipUpload(e.target.files?.[0])}
            />
            <button
              type="button"
              disabled={uploading}
              onClick={() => zipInputRef.current?.click()}
              className="flex-1 min-w-[180px] inline-flex items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-semibold text-slate-800 hover:border-indigo-400 hover:bg-indigo-50/40 cursor-pointer"
            >
              <FolderArchive className="h-4 w-4 text-indigo-600" />
              {uploading ? 'Processing Batch...' : 'Upload Contract ZIP (.zip)'}
            </button>

            <input
              ref={multiInputRef}
              type="file"
              multiple
              accept=".pdf,.docx,.txt,.md"
              className="hidden"
              onChange={(e) => handleBatchUpload(e.target.files)}
            />
            <button
              type="button"
              disabled={uploading}
              onClick={() => multiInputRef.current?.click()}
              className="flex-1 min-w-[180px] inline-flex items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-semibold text-slate-800 hover:border-indigo-400 hover:bg-indigo-50/40 cursor-pointer"
            >
              <Upload className="h-4 w-4 text-indigo-600" />
              Select Multiple PDF/DOCX Files
            </button>
          </div>
        </div>

        {batchSummary && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900">
            Batch complete: screened <strong>{batchSummary.processed_count}</strong> contract(s)
            {batchSummary.skipped_count > 0 ? ` (${batchSummary.skipped_count} skipped)` : ''}.
          </div>
        )}
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
            {error}
          </div>
        )}
      </section>

      {/* KPIs */}
      {portfolio && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Screened Portfolio Contracts
            </p>
            <p className="text-2xl font-bold text-slate-900 mt-1 tabular-nums">
              {portfolio.total_contracts}
            </p>
          </div>
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 shadow-xs">
            <p className="text-xs font-semibold uppercase tracking-wider text-indigo-700">
              Structured Fields Extracted
            </p>
            <p className="text-2xl font-bold text-indigo-900 mt-1 tabular-nums">
              {portfolio.total_extracted_fields}
            </p>
          </div>
          <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4 shadow-xs">
            <p className="text-xs font-semibold uppercase tracking-wider text-amber-800">
              Detected Anomalies & Breaches
            </p>
            <p className="text-2xl font-bold text-amber-900 mt-1 tabular-nums">
              {portfolio.total_anomalies}
            </p>
          </div>
        </div>
      )}

      {/* Kira-Style Structured Extraction Matrix */}
      <section className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Table2 className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-bold text-slate-900">
              Extracted Fields Comparison Matrix
            </h2>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter by contract, law, cap, notice..."
              className="w-full rounded-lg border border-slate-200 pl-8 pr-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-50 text-slate-600 border-b border-slate-200">
                <th className="py-2.5 px-4 font-semibold">Contract</th>
                <th className="py-2.5 px-3 font-semibold">Risk (G/A/R)</th>
                {KEY_COLUMNS.map((col) => (
                  <th key={col} className="py-2.5 px-3 font-semibold whitespace-nowrap">
                    {col}
                  </th>
                ))}
                <th className="py-2.5 px-3 font-semibold">Anomalies</th>
                <th className="py-2.5 px-3 font-semibold">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {!loading && filteredContracts.length === 0 && (
                <tr>
                  <td colSpan={10} className="py-8 text-center text-slate-500">
                    No contracts in portfolio yet. Upload a ZIP/batch or click &ldquo;Load 3-Contract Demo Portfolio&rdquo;.
                  </td>
                </tr>
              )}
              {filteredContracts.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70">
                  <td className="py-2.5 px-4 font-semibold text-slate-900">
                    <div>{c.title}</div>
                    <div className="text-[11px] font-normal text-slate-400">{c.contract_type}</div>
                  </td>
                  <td className="py-2.5 px-3 whitespace-nowrap tabular-nums">
                    <span className="text-emerald-700 font-bold">{c.summary.auto_approved_green}</span> /{' '}
                    <span className="text-amber-700 font-bold">{c.summary.escalated_amber}</span> /{' '}
                    <span className="text-rose-700 font-bold">{c.summary.high_risk_red}</span>
                  </td>
                  {KEY_COLUMNS.map((col) => (
                    <td key={col} className="py-2.5 px-3 text-slate-700 max-w-[180px]">
                      {c.field_map[col] ? (
                        <span className="inline-block rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-800">
                          {c.field_map[col]}
                        </span>
                      ) : (
                        <span className="text-slate-300">—</span>
                      )}
                    </td>
                  ))}
                  <td className="py-2.5 px-3">
                    {c.anomaly_count > 0 ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                        <AlertTriangle className="h-3 w-3" /> {c.anomaly_count}
                      </span>
                    ) : (
                      <span className="text-emerald-700 font-medium">Clean</span>
                    )}
                  </td>
                  <td className="py-2.5 px-3">
                    <button
                      type="button"
                      onClick={() => onOpenContract(c.id)}
                      className="inline-flex items-center gap-1 text-indigo-600 font-semibold hover:underline cursor-pointer"
                    >
                      Inspect <ExternalLink className="h-3 w-3" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Luminance-Style Portfolio Anomaly Feed */}
      {portfolio?.anomalies?.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600" />
            <h2 className="text-base font-bold text-slate-900">
              Portfolio Anomaly & Playbook Breach Feed
            </h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {portfolio.anomalies.map((a) => (
              <div
                key={a.id}
                className={`rounded-lg border p-3.5 text-xs ${
                  a.severity === 'High'
                    ? 'border-rose-200 bg-rose-50/50'
                    : 'border-amber-200 bg-amber-50/50'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-bold text-slate-900">{a.title}</span>
                  <span className="rounded bg-white border border-slate-200 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                    {a.anomaly_type} · {a.severity}
                  </span>
                </div>
                <p className="text-slate-700">{a.description}</p>
                <p className="text-[11px] text-slate-500 mt-1">
                  Contract: <strong>{a.contract_title}</strong> · {a.baseline_stat}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
