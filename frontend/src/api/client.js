import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,  // 30s for quick endpoints
})

// No timeout for heavy LLM pipeline calls (summarize + 5 hallucinations + voter)
const slowApi = axios.create({
  baseURL: '/api',
  timeout: 0,
})

export const summarize = (text) =>
  slowApi.post('/summarize', { text }).then((r) => r.data)

export const generateHallucinations = (document, summary) =>
  slowApi.post('/generate-hallucinations', { document, summary }).then((r) => r.data)

export const vote = (doc_context, summary_sentence) =>
  slowApi.post('/vote', { doc_context, summary_sentence }).then((r) => r.data)

export const runPipeline = (text) =>
  slowApi.post('/run-pipeline', { text }).then((r) => r.data)

export const buildDataset = () =>
  api.post('/build-dataset').then((r) => r.data)

export const getDatasetStatus = () =>
  api.get('/dataset-status').then((r) => r.data)

export const startTraining = () =>
  api.post('/start-training').then((r) => r.data)

export const getTrainingStatus = () =>
  api.get('/training-status').then((r) => r.data)

// ── Dataset store ────────────────────────────────────────────────────────────
export const saveToDataset = (payload) =>
  api.post('/dataset/save', payload).then((r) => r.data)

export const addArticle = (text, title = '', category = '', source = '') =>
  api.post('/dataset/add', { text, title, category, source }).then((r) => r.data)

export const addFolder = (files) =>
  api.post('/dataset/add-folder', { files }).then((r) => r.data)

export const getJobs = () =>
  api.get('/dataset/jobs').then((r) => r.data)

export const getJob = (jid) =>
  api.get(`/dataset/jobs/${jid}`).then((r) => r.data)

export const listDataset = () =>
  api.get('/dataset/list').then((r) => r.data)

export const getDatasetEntry = (id) =>
  api.get(`/dataset/${id}`).then((r) => r.data)

export const approveHallucination = (entryId, errorTypeKey, approved) =>
  api.patch(`/dataset/${entryId}/hallucination/${errorTypeKey}`, { approved })
    .then((r) => r.data)

export const setEntryStatus = (entryId, status) =>
  api.patch(`/dataset/${entryId}/status`, { status }).then((r) => r.data)

export const deleteEntry = (entryId) =>
  api.delete(`/dataset/${entryId}`).then((r) => r.data)

export const regenerateEntry = (entryId) =>
  api.post(`/dataset/${entryId}/regenerate`).then((r) => r.data)

export const buildSFT = () =>
  api.post('/dataset/build-sft').then((r) => r.data)

// ── Model check ──────────────────────────────────────────────────────────────
export const getModelInfo = () =>
  api.get('/model/info').then((r) => r.data)

export const modelCheck = (document, summary) =>
  slowApi.post('/model/check', { document, summary }).then((r) => r.data)
