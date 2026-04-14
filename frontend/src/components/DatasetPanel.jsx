import { useState, useEffect, useRef } from 'react'
import {
  listDataset, getDatasetEntry,
  approveHallucination, setEntryStatus,
  deleteEntry, buildSFT,
  addArticle, addFolder, getJobs,
  regenerateEntry,
} from '../api/client'

const STATUS_STYLE = {
  pending:  'bg-yellow-100 text-yellow-700',
  approved: 'bg-green-100 text-green-700',
  rejected: 'bg-red-100 text-red-700',
}

const STATUS_LABEL = {
  pending:  'Chờ duyệt',
  approved: 'Đã duyệt',
  rejected: 'Từ chối',
}

const ERROR_COLOR = {
  'Entity Error':         'border-red-300',
  'Predicate Error':      'border-orange-300',
  'Circumstance Error':   'border-yellow-300',
  'Co-reference Error':   'border-purple-300',
  'Discourse Link Error': 'border-blue-300',
}

// ── Approval toggle ────────────────────────────────────────────────────────
function ApprovalToggle({ value, onChange }) {
  return (
    <div className="flex gap-1">
      <button
        onClick={() => onChange(true)}
        className={`px-2 py-0.5 text-xs rounded-l-md border font-medium transition-colors
          ${value === true ? 'bg-green-500 text-white border-green-500' : 'bg-white text-gray-500 border-gray-300 hover:bg-green-50'}`}
      >✓ Duyệt</button>
      <button
        onClick={() => onChange(false)}
        className={`px-2 py-0.5 text-xs rounded-r-md border font-medium transition-colors
          ${value === false ? 'bg-red-500 text-white border-red-500' : 'bg-white text-gray-500 border-gray-300 hover:bg-red-50'}`}
      >✗ Bỏ</button>
    </div>
  )
}

// ── Hallucination slot ────────────────────────────────────────────────────
function HallucinationSlot({ errorKey, slot, onApprove }) {
  const label   = slot.label
  const result  = slot.result
  const border  = ERROR_COLOR[label] || 'border-gray-300'

  return (
    <div className={`border-l-4 ${border} rounded-r-lg bg-white p-3 mb-2`}>
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs font-semibold text-gray-600">{label}</span>
        <ApprovalToggle
          value={slot.approved}
          onChange={(v) => onApprove(errorKey, v)}
        />
      </div>
      {result ? (
        <div className="space-y-1">
          {result.modified_text && (
            <p className="text-xs text-gray-700 italic">
              "{result.modified_text}"
            </p>
          )}
          {(result.wrong_information || result['wrong information']) && (
            <p className="text-xs text-gray-500">
              <span className="font-medium">Sai:</span>{' '}
              {result.wrong_information || result['wrong information']}
            </p>
          )}
        </div>
      ) : (
        <p className="text-xs text-gray-400 italic">Không có dữ liệu lỗi.</p>
      )}
    </div>
  )
}

// ── Entry detail ───────────────────────────────────────────────────────────
function EntryDetail({ entryId, onUpdate, onQueued }) {
  const [entry,        setEntry]        = useState(null)
  const [loading,      setLoading]      = useState(true)
  const [regenerating, setRegenerating] = useState(false)

  useEffect(() => {
    setLoading(true)
    getDatasetEntry(entryId).then(setEntry).finally(() => setLoading(false))
  }, [entryId])

  // Refresh entry when parent signals an update (job finished)
  useEffect(() => {
    if (!entry) return
    getDatasetEntry(entryId).then(setEntry)
  }, [onUpdate])  // eslint-disable-line react-hooks/exhaustive-deps

  const handleApprove = async (errorKey, approved) => {
    const updated = await approveHallucination(entryId, errorKey, approved)
    setEntry((prev) => {
      const next = { ...prev }
      next.hallucinations[errorKey].approved = approved
      next.status = updated.status
      return next
    })
    onUpdate()
  }

  const handleSetStatus = async (status) => {
    await setEntryStatus(entryId, status)
    setEntry((prev) => ({ ...prev, status }))
    onUpdate()
  }

  const handleRegenerate = async () => {
    setRegenerating(true)
    try {
      await regenerateEntry(entryId)   // returns immediately with job_id
      onQueued()                        // start polling — job card shows progress
    } finally {
      setRegenerating(false)
    }
  }

  // Check if all hallucination results are null
  const allEmpty = entry && Object.values(entry.hallucinations).every((s) => !s.result)

  if (loading) return <div className="p-6 text-gray-400 text-sm">Đang tải…</div>
  if (!entry)  return <div className="p-6 text-red-400 text-sm">Không tìm thấy entry.</div>

  const approvedCount = Object.values(entry.hallucinations)
    .filter((s) => s.approved === true).length
  const total = Object.keys(entry.hallucinations).length

  return (
    <div className="p-4 overflow-y-auto h-full">
      {/* Header */}
      <div className="flex items-start gap-2 mb-4">
        <div className="flex-1">
          <p className="text-xs text-gray-400">{entry.category} · {entry.id}</p>
          <p className="text-sm font-medium text-gray-700 mt-0.5 line-clamp-2">
            {entry.title || entry.document.slice(0, 80)}
          </p>
        </div>
        <span className={`text-xs font-bold px-2 py-0.5 rounded-full shrink-0 ${STATUS_STYLE[entry.status]}`}>
          {STATUS_LABEL[entry.status]}
        </span>
      </div>

      {/* Warning + regenerate if all results are null */}
      {allEmpty && (
        <div className="mb-3 p-3 bg-orange-50 border border-orange-200 rounded-lg flex items-start gap-2">
          <span className="text-orange-500 shrink-0">⚠</span>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-orange-700">Không có dữ liệu hallucination</p>
            <p className="text-xs text-orange-600 mt-0.5">LLM không parse được JSON khi xử lý bài này. Bấm Tái tạo để chạy lại.</p>
          </div>
          <button
            onClick={handleRegenerate}
            disabled={regenerating}
            className="shrink-0 px-3 py-1.5 text-xs bg-orange-500 text-white rounded-lg hover:bg-orange-600 disabled:opacity-50 font-medium transition-colors"
          >
            {regenerating ? 'Đang tạo…' : 'Tái tạo'}
          </button>
        </div>
      )}

      {/* Quick actions */}
      <div className="flex gap-2 mb-4">
        <button
          onClick={() => handleSetStatus('approved')}
          className="flex-1 py-1.5 text-xs bg-green-600 text-white rounded-lg hover:bg-green-700 font-medium"
        >
          ✓ Duyệt tất cả
        </button>
        <button
          onClick={() => handleSetStatus('rejected')}
          className="flex-1 py-1.5 text-xs bg-red-500 text-white rounded-lg hover:bg-red-600 font-medium"
        >
          ✗ Từ chối tất cả
        </button>
      </div>

      {/* Summary */}
      <div className="mb-4 p-3 bg-blue-50 rounded-lg">
        <p className="text-xs font-medium text-blue-700 mb-1">
          Tóm tắt · {approvedCount}/{total} hallucination được duyệt
        </p>
        <p className="text-xs text-gray-700 leading-relaxed">{entry.summary}</p>
      </div>

      {/* Hallucinations */}
      <div>
        <p className="text-xs font-medium text-gray-500 mb-2">Hallucinations</p>
        {Object.entries(entry.hallucinations).map(([key, slot]) => (
          <HallucinationSlot
            key={key}
            errorKey={key}
            slot={slot}
            onApprove={handleApprove}
          />
        ))}
      </div>

      {/* Document (collapsible) */}
      <details className="mt-4">
        <summary className="text-xs text-gray-400 cursor-pointer hover:text-gray-600">
          Xem bài báo gốc
        </summary>
        <p className="mt-2 text-xs text-gray-600 leading-relaxed whitespace-pre-wrap bg-gray-50 rounded p-3">
          {entry.document}
        </p>
      </details>
    </div>
  )
}

// ── Word-count badge ───────────────────────────────────────────────────────
function WordBadge({ words }) {
  const ok = words >= 300 && words <= 1000
  return (
    <span className={`text-xs px-1.5 py-0.5 rounded-full font-medium ${
      ok ? 'bg-green-100 text-green-700' : 'bg-yellow-100 text-yellow-700'
    }`}>
      {words} từ{!ok && ' ⚠'}
    </span>
  )
}

// ── Step 1: Upload ─────────────────────────────────────────────────────────
function UploadStep({ onStaged, onClose }) {
  const [tab,          setTab]          = useState('single')
  const [text,         setText]         = useState('')
  const [pendingFiles, setPendingFiles] = useState([])  // [{filename,text,words}]
  const fileInputRef = useRef()

  const wordCount = (s) => s.split(/\s+/).filter(Boolean).length

  const handleFolderChange = async (e) => {
    const picked = Array.from(e.target.files).filter((f) => f.name.endsWith('.txt'))
    const results = await Promise.all(
      picked.map(
        (f) =>
          new Promise((res) => {
            const reader = new FileReader()
            reader.onload = (ev) => {
              const t = ev.target.result
              res({ filename: f.name, text: t, words: wordCount(t) })
            }
            reader.readAsText(f, 'utf-8')
          })
      )
    )
    setPendingFiles(results)
  }

  const handleNext = () => {
    if (tab === 'single') {
      const t = text.trim()
      if (!t) return
      onStaged([{ filename: 'Bài báo', text: t, words: wordCount(t) }])
    } else {
      if (!pendingFiles.length) return
      onStaged(pendingFiles)
    }
  }

  const canNext = tab === 'single' ? text.trim().length > 0 : pendingFiles.length > 0

  return (
    <>
      {/* Tabs */}
      <div className="flex border-b border-gray-100 px-5 pt-3 gap-4">
        {[['single', 'Từng bài'], ['folder', 'Cả folder']].map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`pb-2 text-sm font-medium border-b-2 transition-colors ${
              tab === key
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-gray-400 hover:text-gray-600'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="p-5 space-y-3">
        {tab === 'single' ? (
          <>
            <textarea
              autoFocus
              className="w-full h-44 p-3 border border-gray-300 rounded-lg text-sm
                         focus:outline-none focus:ring-2 focus:ring-blue-400 resize-none"
              placeholder="Dán nội dung bài báo vào đây… (300–1000 từ)"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            {text && <WordBadge words={text.split(/\s+/).filter(Boolean).length} />}
          </>
        ) : (
          <>
            <div
              onClick={() => fileInputRef.current?.click()}
              className="border-2 border-dashed border-gray-300 rounded-xl p-8
                         text-center cursor-pointer hover:border-blue-400 hover:bg-blue-50
                         transition-colors"
            >
              <p className="text-2xl mb-2">📁</p>
              <p className="text-sm font-medium text-gray-600">Chọn folder chứa file .txt</p>
              <p className="text-xs text-gray-400 mt-1">Chỉ đọc file .txt, bỏ qua file khác</p>
              <input
                ref={fileInputRef}
                type="file"
                className="hidden"
                webkitdirectory="true"
                multiple
                accept=".txt"
                onChange={handleFolderChange}
              />
            </div>
            {pendingFiles.length > 0 && (
              <p className="text-xs text-blue-600 font-medium">
                Đã tải <strong>{pendingFiles.length}</strong> file — bấm Tiếp theo để xem danh sách
              </p>
            )}
          </>
        )}
      </div>

      <div className="flex justify-end gap-2 px-5 pb-4">
        <button onClick={onClose} className="px-4 py-2 text-sm text-gray-500 hover:text-gray-700">Huỷ</button>
        <button
          onClick={handleNext}
          disabled={!canNext}
          className="px-5 py-2 bg-blue-600 text-white text-sm rounded-lg
                     hover:bg-blue-700 disabled:opacity-50 font-medium transition-colors"
        >
          Tiếp theo →
        </button>
      </div>
    </>
  )
}

// ── Step 2: Review & confirm ───────────────────────────────────────────────
function ReviewStep({ staged, onBack, onClose, onQueued }) {
  const [items,   setItems]   = useState(() => staged.map((f, i) => ({ ...f, id: i, selected: true })))
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')

  const toggle   = (id) => setItems((prev) => prev.map((f) => f.id === id ? { ...f, selected: !f.selected } : f))
  const removeIt = (id) => setItems((prev) => prev.filter((f) => f.id !== id))

  const selected  = items.filter((f) => f.selected)
  const warnCount = selected.filter((f) => f.words < 300 || f.words > 1000).length
  const allOn     = items.length > 0 && items.every((f) => f.selected)

  const handleProcess = async () => {
    if (!selected.length) return
    setError('')
    setLoading(true)
    try {
      const payload = selected.map((f) => ({ filename: f.filename, text: f.text }))
      if (payload.length === 1) {
        await addArticle(payload[0].text, payload[0].filename)
      } else {
        await addFolder(payload)
      }
      onQueued()
      onClose()
    } catch (e) {
      setError(e?.response?.data?.detail || String(e))
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      {/* Summary bar */}
      <div className="px-5 py-3 border-b border-gray-100 flex items-center gap-3">
        <span className="text-sm text-gray-600">
          <strong className="text-gray-800">{selected.length}</strong>/{items.length} bài được chọn
        </span>
        {warnCount > 0 && (
          <span className="text-xs bg-yellow-50 text-yellow-700 px-2 py-0.5 rounded-full">
            {warnCount} bài ngoài 300–1000 từ (có thể bị bỏ qua)
          </span>
        )}
        <label className="ml-auto flex items-center gap-1.5 text-xs text-gray-500 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={allOn}
            onChange={() => setItems((prev) => prev.map((f) => ({ ...f, selected: !allOn })))}
            className="rounded"
          />
          Chọn tất cả
        </label>
      </div>

      {/* File list */}
      <div className="overflow-y-auto px-5 py-2 space-y-1" style={{ maxHeight: '320px' }}>
        {items.map((f) => (
          <div
            key={f.id}
            className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors ${
              f.selected ? 'border-blue-200 bg-blue-50' : 'border-gray-100 bg-gray-50 opacity-50'
            }`}
          >
            <input
              type="checkbox"
              checked={f.selected}
              onChange={() => toggle(f.id)}
              className="rounded shrink-0"
            />
            <span className="flex-1 text-xs text-gray-700 truncate font-medium" title={f.filename}>
              {f.filename}
            </span>
            <WordBadge words={f.words} />
            <button
              onClick={() => removeIt(f.id)}
              className="text-gray-300 hover:text-red-400 text-sm leading-none shrink-0 transition-colors"
              title="Xoá"
            >×</button>
          </div>
        ))}
        {items.length === 0 && (
          <p className="text-xs text-gray-400 text-center py-6">Không còn bài nào.</p>
        )}
      </div>

      {/* Info */}
      <div className="mx-5 my-2 bg-gray-50 rounded-lg p-3 text-xs text-gray-500 flex gap-2">
        <span>ℹ</span>
        <span>Pipeline chạy ngầm sau khi xác nhận — bạn có thể tiếp tục làm việc. Danh sách tự cập nhật khi xong.</span>
      </div>

      {error && <p className="mx-5 text-xs text-red-600 bg-red-50 rounded p-2">{error}</p>}

      <div className="flex justify-between items-center px-5 pb-4 pt-1">
        <button onClick={onBack} className="text-sm text-gray-400 hover:text-gray-600">← Quay lại</button>
        <div className="flex gap-2">
          <button onClick={onClose} className="px-4 py-2 text-sm text-gray-500 hover:text-gray-700">Huỷ</button>
          <button
            onClick={handleProcess}
            disabled={loading || selected.length === 0}
            className="px-5 py-2 bg-blue-600 text-white text-sm rounded-lg
                       hover:bg-blue-700 disabled:opacity-50 font-medium transition-colors"
          >
            {loading ? 'Đang gửi…' : `Xử lý ${selected.length} bài`}
          </button>
        </div>
      </div>
    </>
  )
}

// ── Add Article Modal (2-step) ─────────────────────────────────────────────
function AddArticleModal({ onClose, onQueued }) {
  const [step,   setStep]   = useState('upload')   // 'upload' | 'review'
  const [staged, setStaged] = useState([])

  const handleStaged = (files) => {
    setStaged(files)
    setStep('review')
  }

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-xl">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
          <div>
            <h3 className="font-semibold text-gray-800">Thêm bài vào Dataset</h3>
            <div className="flex items-center gap-1 mt-1">
              {['upload', 'review'].map((s, i) => (
                <span key={s} className="flex items-center gap-1">
                  {i > 0 && <span className="text-gray-200 text-xs">›</span>}
                  <span className={`text-xs ${step === s ? 'text-blue-600 font-medium' : 'text-gray-300'}`}>
                    {s === 'upload' ? '1. Chọn bài' : '2. Xem & xác nhận'}
                  </span>
                </span>
              ))}
            </div>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">×</button>
        </div>

        {step === 'upload'
          ? <UploadStep onStaged={handleStaged} onClose={onClose} />
          : <ReviewStep staged={staged} onBack={() => setStep('upload')} onClose={onClose} onQueued={onQueued} />
        }
      </div>
    </div>
  )
}


// ── Job card ───────────────────────────────────────────────────────────────
function JobCard({ job, startedAt, onDismiss }) {
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    if (job.status !== 'running') return
    const t = setInterval(() => setElapsed(Math.floor((Date.now() - startedAt) / 1000)), 1000)
    return () => clearInterval(t)
  }, [job.status, startedAt])

  const pct    = job.total ? Math.round((job.done / job.total) * 100) : 0
  const isDone = job.status !== 'running'

  const fmtElapsed = (s) => s < 60 ? `${s}s` : `${Math.floor(s / 60)}m${s % 60}s`

  return (
    <div className={`rounded-xl border text-xs transition-all ${
      job.status === 'running' ? 'bg-blue-50 border-blue-200 text-blue-800'
      : job.status === 'done'  ? 'bg-green-50 border-green-200 text-green-800'
      : 'bg-red-50 border-red-200 text-red-700'
    }`}>
      <div className="flex items-center gap-2 px-3 py-2">
        {/* Icon / spinner */}
        <span className="shrink-0 text-sm">
          {job.status === 'running' ? '⏳' : job.status === 'done' ? '✓' : '✗'}
        </span>

        {/* Label */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between gap-1">
            <span className="font-semibold truncate">
              {job.status === 'running'
                ? `Đang xử lý bài ${job.done + 1}/${job.total}…`
                : job.status === 'done'
                ? `Hoàn thành ${job.done}/${job.total} bài`
                : `Lỗi — ${job.failed} bài thất bại`}
            </span>
            {job.status === 'running'
              ? <span className="shrink-0 tabular-nums opacity-60">{fmtElapsed(elapsed)}</span>
              : <button onClick={onDismiss} className="shrink-0 opacity-40 hover:opacity-80 leading-none text-sm">×</button>
            }
          </div>

          {/* Progress bar + % */}
          {job.status === 'running' && (
            <div className="mt-1.5 flex items-center gap-2">
              <div className="flex-1 bg-blue-200 rounded-full h-1.5">
                <div
                  className="bg-blue-500 h-1.5 rounded-full transition-all duration-700"
                  style={{ width: `${pct}%` }}
                />
              </div>
              <span className="shrink-0 tabular-nums font-semibold text-blue-700 w-9 text-right">
                {pct}%
              </span>
            </div>
          )}

          {/* Stats row */}
          <div className="flex gap-3 mt-1 opacity-70">
            {job.done > 0 && <span>{job.done} xong</span>}
            {job.failed > 0 && <span className="text-orange-600">{job.failed} thất bại</span>}
            {job.status === 'running' && job.total > 0 && (
              <span>{job.total - job.done - job.failed} còn lại</span>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}


// ── Main panel ─────────────────────────────────────────────────────────────
export default function DatasetPanel() {
  const [entries,    setEntries]    = useState([])
  const [selected,   setSelected]   = useState(null)
  const [filterSt,   setFilterSt]   = useState('all')
  const [buildState, setBuildState] = useState(null)
  const [loading,    setLoading]    = useState(false)
  const [showModal,  setShowModal]  = useState(false)
  const [jobs,       setJobs]       = useState({})          // jid → job
  const [dismissed,  setDismissed]  = useState(new Set())   // jids to hide
  const pollRef    = useRef(null)
  const jobMetaRef = useRef({})    // jid → { startedAt, autoDismissTimer }
  const prevDoneRef = useRef({})   // jid → last seen done count

  const reload = () =>
    listDataset().then((r) => setEntries(r.entries || []))

  const dismissJob = (jid) => {
    clearTimeout(jobMetaRef.current[jid]?.autoDismissTimer)
    setDismissed((prev) => new Set([...prev, jid]))
  }

  const scheduleAutoDismiss = (jid) => {
    const timer = setTimeout(() => dismissJob(jid), 15000)
    if (jobMetaRef.current[jid]) jobMetaRef.current[jid].autoDismissTimer = timer
  }

  const pollJobs = async () => {
    try {
      const { jobs: j } = await getJobs()

      // Track start times and auto-dismiss for newly finished jobs
      for (const [jid, job] of Object.entries(j)) {
        if (!jobMetaRef.current[jid]) {
          jobMetaRef.current[jid] = { startedAt: Date.now() }
        }
        // When a job just finished, schedule auto-dismiss
        if (job.status !== 'running' && !jobMetaRef.current[jid].autoDismissTimer) {
          scheduleAutoDismiss(jid)
        }
      }

      setJobs(j)

      // Only reload entry list when done count actually increases
      let needsReload = false
      for (const [jid, job] of Object.entries(j)) {
        const prev = prevDoneRef.current[jid] ?? -1
        if (job.done > prev) {
          needsReload = true
          prevDoneRef.current[jid] = job.done
        }
      }
      if (needsReload) reload()

      const hasRunning = Object.values(j).some((x) => x.status === 'running')
      if (hasRunning) {
        pollRef.current = setTimeout(pollJobs, 8000)
      } else if (!needsReload) {
        // Final reload when all done but no new entries
        reload()
      }
    } catch (_) {}
  }

  useEffect(() => {
    reload()
    return () => {
      clearTimeout(pollRef.current)
      Object.values(jobMetaRef.current).forEach((m) => clearTimeout(m.autoDismissTimer))
    }
  }, [])

  const handleQueued = () => {
    clearTimeout(pollRef.current)
    pollRef.current = setTimeout(pollJobs, 2000)
  }

  const filtered = filterSt === 'all'
    ? entries
    : entries.filter((e) => e.status === filterSt)

  const counts = {
    all:      entries.length,
    pending:  entries.filter((e) => e.status === 'pending').length,
    approved: entries.filter((e) => e.status === 'approved').length,
    rejected: entries.filter((e) => e.status === 'rejected').length,
  }

  const handleDelete = async (id) => {
    await deleteEntry(id)
    setEntries((prev) => prev.filter((e) => e.id !== id))
    if (selected === id) setSelected(null)
  }

  const handleBuildSFT = async () => {
    setLoading(true)
    setBuildState(null)
    try {
      const r = await buildSFT()
      setBuildState(r)
    } catch (e) {
      setBuildState({ error: e?.response?.data?.detail || String(e) })
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
    {showModal && (
      <AddArticleModal
        onClose={() => setShowModal(false)}
        onQueued={handleQueued}
      />
    )}

    <div className="flex gap-4 h-[calc(100vh-140px)]">
      {/* ── Left: list ──────────────────────────────────────── */}
      <div className="w-72 shrink-0 bg-white rounded-2xl shadow flex flex-col">
        {/* Add button */}
        <div className="p-2 border-b border-gray-100 space-y-2">
          <button
            onClick={() => setShowModal(true)}
            className="w-full py-2 text-sm bg-blue-600 text-white rounded-lg
                       hover:bg-blue-700 font-medium transition-colors"
          >
            + Thêm bài báo
          </button>

          {/* Active jobs */}
          {Object.entries(jobs)
            .filter(([jid]) => !dismissed.has(jid))
            .map(([jid, job]) => (
              <JobCard
                key={jid}
                job={job}
                startedAt={jobMetaRef.current[jid]?.startedAt ?? Date.now()}
                onDismiss={() => dismissJob(jid)}
              />
            ))}
        </div>

        {/* Filter tabs */}
        <div className="flex border-b border-gray-100 p-2 gap-1">
          {['all', 'pending', 'approved', 'rejected'].map((s) => (
            <button
              key={s}
              onClick={() => setFilterSt(s)}
              className={`flex-1 text-xs py-1 rounded-md font-medium transition-colors ${
                filterSt === s ? 'bg-blue-600 text-white' : 'text-gray-500 hover:bg-gray-100'
              }`}
            >
              {s === 'all' ? 'Tất cả' : STATUS_LABEL[s]}
              <span className="ml-1 opacity-70">({counts[s]})</span>
            </button>
          ))}
        </div>

        {/* List */}
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {filtered.length === 0 && (
            <p className="text-xs text-gray-400 text-center mt-8">
              Chưa có entry nào.
            </p>
          )}
          {filtered.map((e) => (
            <div
              key={e.id}
              onClick={() => setSelected(e.id)}
              className={`p-2 rounded-lg cursor-pointer group transition-colors ${
                selected === e.id ? 'bg-blue-50 border border-blue-200' : 'hover:bg-gray-50'
              }`}
            >
              <div className="flex items-start justify-between gap-1">
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-gray-700 truncate">
                    {e.title || `Entry ${e.id}`}
                  </p>
                  <p className="text-xs text-gray-400 mt-0.5">{e.category} · {e.id}</p>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <span className={`text-xs px-1.5 py-0.5 rounded-full font-medium ${STATUS_STYLE[e.status]}`}>
                    {STATUS_LABEL[e.status]}
                  </span>
                  <button
                    onClick={(ev) => { ev.stopPropagation(); handleDelete(e.id) }}
                    className="opacity-0 group-hover:opacity-100 text-gray-300 hover:text-red-400 transition-opacity text-sm leading-none"
                    title="Xóa"
                  >×</button>
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Build SFT button */}
        <div className="p-3 border-t border-gray-100">
          <button
            onClick={handleBuildSFT}
            disabled={loading || counts.approved === 0}
            className="w-full py-2 text-xs bg-purple-600 text-white rounded-lg
                       hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed
                       font-medium transition-colors"
          >
            {loading ? 'Đang build…' : `Build SFT (${counts.approved} bài approved)`}
          </button>
          {buildState && (
            <div className={`mt-2 text-xs rounded-lg p-2.5 space-y-1 ${
              buildState.error
                ? 'bg-red-50 text-red-600'
                : buildState.train === 0 && buildState.valid === 0 && buildState.test === 0
                ? 'bg-yellow-50 text-yellow-700'
                : 'bg-green-50 text-green-700'
            }`}>
              {buildState.error ? (
                <p>{buildState.error}</p>
              ) : buildState.train === 0 && buildState.valid === 0 && buildState.test === 0 ? (
                <p>Không có mẫu nào — kiểm tra lại từng hallucination đã được duyệt chưa.</p>
              ) : (
                <>
                  <p className="font-semibold">Build thành công</p>
                  <p>{buildState.entries ?? '?'} bài · {(buildState.train ?? 0) + (buildState.valid ?? 0) + (buildState.test ?? 0)} mẫu tổng</p>
                  <p className="opacity-80">Train {buildState.train} · Valid {buildState.valid} · Test {buildState.test}</p>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {/* ── Right: detail ────────────────────────────────────── */}
      <div className="flex-1 bg-white rounded-2xl shadow overflow-hidden">
        {selected ? (
          <EntryDetail
            key={selected}
            entryId={selected}
            onUpdate={reload}
            onQueued={handleQueued}
          />
        ) : (
          <div className="h-full flex items-center justify-center text-gray-400 text-sm">
            Chọn một bài báo để xem chi tiết
          </div>
        )}
      </div>
    </div>
    </>
  )
}
