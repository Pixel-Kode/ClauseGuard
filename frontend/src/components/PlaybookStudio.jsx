import React, { useEffect, useState } from 'react';
import { BookMarked, Plus, RotateCcw, Save, Trash2, CheckCircle2 } from 'lucide-react';
import { api } from '../api';
import { RiskBadge } from './Badge';

export default function PlaybookStudio() {
  const [rules, setRules] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const [showCreate, setShowCreate] = useState(false);
  const [newRule, setNewRule] = useState({
    category_name: '',
    default_level: 'Red',
    preferred_position: '',
    explanation: '',
    fallback_clause: '',
    keywords_text: '',
    max_notice_days: '',
  });

  const loadRules = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.getPlaybook();
      setRules(data);
      const nextDrafts = {};
      for (const r of data) {
        nextDrafts[r.id] = {
          default_level: r.default_level,
          preferred_position: r.preferred_position,
          explanation: r.explanation,
          fallback_clause: r.fallback_clause,
          max_notice_days: r.max_notice_days ?? '',
          keywords_text: (r.keywords || []).join(', '),
          is_active: r.is_active,
        };
      }
      setDrafts(nextDrafts);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRules();
  }, []);

  const updateDraft = (id, field, value) => {
    setDrafts((prev) => ({
      ...prev,
      [id]: { ...prev[id], [field]: value },
    }));
  };

  const handleSave = async (rule) => {
    const d = drafts[rule.id];
    if (!d) return;
    setSavingId(rule.id);
    setMessage('');
    setError('');
    try {
      await api.updatePlaybookRule(rule.id, {
        default_level: d.default_level,
        preferred_position: d.preferred_position,
        explanation: d.explanation,
        fallback_clause: d.fallback_clause,
        max_notice_days: d.max_notice_days === '' ? null : Number(d.max_notice_days),
        keywords: d.keywords_text
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        is_active: d.is_active,
      });
      await loadRules();
      setMessage(`Saved playbook rule "${rule.category_name}". New contract screenings will apply it live.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingId(null);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    setMessage('');
    try {
      await api.createPlaybookRule({
        category_name: newRule.category_name,
        default_level: newRule.default_level,
        preferred_position: newRule.preferred_position,
        explanation: newRule.explanation,
        fallback_clause: newRule.fallback_clause,
        max_notice_days: newRule.max_notice_days === '' ? null : Number(newRule.max_notice_days),
        keywords: newRule.keywords_text
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        is_active: true,
      });
      setShowCreate(false);
      setNewRule({
        category_name: '',
        default_level: 'Red',
        preferred_position: '',
        explanation: '',
        fallback_clause: '',
        keywords_text: '',
        max_notice_days: '',
      });
      await loadRules();
      setMessage('Custom playbook rule created and activated.');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (rule) => {
    try {
      await api.deletePlaybookRule(rule.id);
      await loadRules();
      setMessage(`Deleted custom rule "${rule.category_name}".`);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReset = async () => {
    setError('');
    setMessage('');
    try {
      await api.resetPlaybook();
      await loadRules();
      setMessage('Playbook reset to default 9 corporate rules.');
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <BookMarked className="h-5 w-5 text-indigo-600" />
            <h1 className="text-xl font-bold text-slate-900">Playbook Studio</h1>
          </div>
          <p className="text-sm text-slate-500 mt-0.5">
            Configure corporate risk stances, numeric limits, fallback clauses, and custom keyword triggers.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            Add Custom Rule
          </button>
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Defaults
          </button>
        </div>
      </div>

      {message && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{message}</span>
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Custom Rule Creator */}
      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-xl border border-indigo-200 bg-white p-5 shadow-xs space-y-4"
        >
          <h2 className="text-base font-bold text-slate-900">New Custom Playbook Rule</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Rule / Category Name</label>
              <input
                required
                value={newRule.category_name}
                onChange={(e) => setNewRule({ ...newRule, category_name: e.target.value })}
                placeholder="e.g., Export Control & Sanctions"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Risk Stance</label>
              <select
                value={newRule.default_level}
                onChange={(e) => setNewRule({ ...newRule, default_level: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
              >
                <option value="Red">Red (High Risk)</option>
                <option value="Green">Green (Safe / Standard)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Trigger Keywords (comma-separated)
              </label>
              <input
                required
                value={newRule.keywords_text}
                onChange={(e) => setNewRule({ ...newRule, keywords_text: e.target.value })}
                placeholder="e.g., sanctions, ofac, embargo"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Risk Explanation</label>
              <textarea
                required
                rows={2}
                value={newRule.explanation}
                onChange={(e) => setNewRule({ ...newRule, explanation: e.target.value })}
                placeholder="Why this clause triggers your corporate policy..."
                className="w-full rounded-lg border border-slate-300 p-2.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Suggested Fallback Clause</label>
              <textarea
                required
                rows={2}
                value={newRule.fallback_clause}
                onChange={(e) => setNewRule({ ...newRule, fallback_clause: e.target.value })}
                placeholder="Standard pre-approved replacement wording..."
                className="w-full rounded-lg border border-slate-300 p-2.5 text-xs"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 cursor-pointer"
            >
              Save Custom Rule
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading playbook rules...
        </div>
      ) : (
        <div className="space-y-4">
          {rules.map((rule) => {
            const d = drafts[rule.id] || {};
            return (
              <div
                key={rule.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <h3 className="text-base font-bold text-slate-900">{rule.category_name}</h3>
                    <RiskBadge level={d.default_level || rule.default_level} />
                    {rule.is_custom && (
                      <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                        Custom Rule
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={Boolean(d.is_active)}
                        onChange={(e) => updateDraft(rule.id, 'is_active', e.target.checked)}
                        className="rounded border-slate-300 accent-indigo-600"
                      />
                      Active
                    </label>
                    {rule.is_custom && (
                      <button
                        type="button"
                        onClick={() => handleDelete(rule)}
                        className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 cursor-pointer"
                        title="Delete custom rule"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={savingId === rule.id}
                      onClick={() => handleSave(rule)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 cursor-pointer"
                    >
                      <Save className="h-3.5 w-3.5" />
                      {savingId === rule.id ? 'Saving...' : 'Save Rule'}
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-12 gap-4 text-xs">
                  <div className="md:col-span-3">
                    <label className="block font-semibold text-slate-600 mb-1">Default Stance</label>
                    <select
                      value={d.default_level || 'Red'}
                      onChange={(e) => updateDraft(rule.id, 'default_level', e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 bg-white text-slate-800"
                    >
                      <option value="Green">Green (Low Risk / Safe)</option>
                      <option value="Red">Red (High Risk)</option>
                    </select>
                  </div>

                  <div className="md:col-span-6">
                    <label className="block font-semibold text-slate-600 mb-1">Preferred Policy Position</label>
                    <input
                      value={d.preferred_position || ''}
                      onChange={(e) => updateDraft(rule.id, 'preferred_position', e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-slate-800"
                    />
                  </div>

                  <div className="md:col-span-3">
                    <label className="block font-semibold text-slate-600 mb-1">
                      Max Notice Days (Optional)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={365}
                      value={d.max_notice_days ?? ''}
                      onChange={(e) => updateDraft(rule.id, 'max_notice_days', e.target.value)}
                      placeholder="e.g., 30"
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-slate-800"
                    />
                  </div>

                  <div className="md:col-span-6">
                    <label className="block font-semibold text-slate-600 mb-1">Plain-English Explanation</label>
                    <textarea
                      rows={2}
                      value={d.explanation || ''}
                      onChange={(e) => updateDraft(rule.id, 'explanation', e.target.value)}
                      className="w-full rounded-lg border border-slate-300 p-2.5 text-slate-800"
                    />
                  </div>

                  <div className="md:col-span-6">
                    <label className="block font-semibold text-slate-600 mb-1">Suggested Fallback Clause</label>
                    <textarea
                      rows={2}
                      value={d.fallback_clause || ''}
                      onChange={(e) => updateDraft(rule.id, 'fallback_clause', e.target.value)}
                      className="w-full rounded-lg border border-slate-300 p-2.5 text-slate-800"
                    />
                  </div>

                  {rule.is_custom && (
                    <div className="md:col-span-12">
                      <label className="block font-semibold text-slate-600 mb-1">
                        Trigger Keywords (comma-separated)
                      </label>
                      <input
                        value={d.keywords_text || ''}
                        onChange={(e) => updateDraft(rule.id, 'keywords_text', e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-slate-800"
                      />
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
