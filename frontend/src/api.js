const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      message = err.detail || message;
    } catch {
      // ignore non-json body
    }
    throw new Error(message);
  }
  return res.json();
}

export const api = {
  getSamples: () => request('/samples'),
  getModelStatus: () => request('/model-status'),
  switchModelMode: (mode) =>
    request('/model-mode', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode }),
    }),
  analyzeText: (payload) =>
    request('/contracts/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  uploadContract: (formData) =>
    request('/contracts/upload', {
      method: 'POST',
      body: formData,
    }),
  listContracts: () => request('/contracts'),
  getContract: (id) => request(`/contracts/${id}`),
  updateThreshold: (id, confidence_threshold) =>
    request(`/contracts/${id}/threshold`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confidence_threshold }),
    }),
  escalateClauses: (clause_ids, reason = 'manual_flag') =>
    request('/clauses/escalate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ clause_ids, reason }),
    }),
  getSmeQueue: (status = 'pending') => request(`/sme/queue?status=${status}`),
  submitSmeReview: (clauseId, payload) =>
    request(`/sme/review/${clauseId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getEvaluationMetrics: () => request('/evaluation/metrics'),
  getReportUrl: (contractId, format = 'md') =>
    `${API_BASE}/contracts/${contractId}/report?format=${format}`,
  getEvaluationCsvUrl: () => `${API_BASE}/evaluation/export`,

  // Playbook Studio
  getPlaybook: () => request('/playbook'),
  createPlaybookRule: (payload) =>
    request('/playbook', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updatePlaybookRule: (ruleId, payload) =>
    request(`/playbook/${ruleId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deletePlaybookRule: (ruleId) =>
    request(`/playbook/${ruleId}`, { method: 'DELETE' }),
  resetPlaybook: () => request('/playbook/reset', { method: 'POST' }),

  // Portfolio, Batch ZIP & ExtractedFields
  getPortfolio: () => request('/portfolio'),
  uploadPortfolioZip: (formData) =>
    request('/portfolio/upload-zip', {
      method: 'POST',
      body: formData,
    }),
  uploadPortfolioBatch: (formData) =>
    request('/portfolio/upload-batch', {
      method: 'POST',
      body: formData,
    }),
  loadDemoPortfolio: () => request('/portfolio/load-demo', { method: 'POST' }),
  getPortfolioCsvUrl: () => `${API_BASE}/portfolio/export`,
  verifyExtractedField: (fieldId) =>
    request(`/extracted-fields/${fieldId}/verify`, { method: 'POST' }),
};
