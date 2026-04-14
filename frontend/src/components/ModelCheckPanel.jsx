import { useState, useEffect } from 'react'
import { getModelInfo, modelCheck, summarize } from '../api/client'

// ── Gauge bar ─────────────────────────────────────────────────────────────────
function GaugeBar({ label, value, color }) {
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-gray-500">{label}</span>
        <span className={`font-bold ${color}`}>{value}%</span>
      </div>
      <div className="w-full bg-gray-100 rounded-full h-2.5">
        <div
          className={`h-2.5 rounded-full transition-all duration-700 ${
            color.includes('green') ? 'bg-green-500' :
            color.includes('red')   ? 'bg-red-500'   : 'bg-blue-500'
          }`}
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  )
}

// ── Model info badge ──────────────────────────────────────────────────────────
function ModelBadge({ info }) {
  if (!info) return null
  if (!info.available) {
    return (
      <div className="text-xs bg-yellow-50 border border-yellow-200 rounded-lg px-3 py-2 text-yellow-700">
        Chưa có model. Hãy train trước ở tab <strong>Training</strong>.
      </div>
    )
  }
  return (
    <div className="text-xs bg-gray-50 border border-gray-200 rounded-lg px-3 py-2 flex gap-4 text-gray-600">
      <span>Model: <strong className="text-gray-800">{info.checkpoint}</strong></span>
      <span>Trained: <strong className="text-gray-800">{info.trained_at}</strong></span>
    </div>
  )
}

// ── Result card ───────────────────────────────────────────────────────────────
function ResultCard({ result }) {
  const [showRaw, setShowRaw] = useState(false)
  const isClean = !result.has_hallucination

  return (
    <div className="space-y-4">
      {/* Verdict */}
      <div className={`rounded-2xl p-5 border-2 ${
        isClean
          ? 'bg-green-50 border-green-300'
          : 'bg-red-50 border-red-300'
      }`}>
        <div className="flex items-center gap-3 mb-1">
          <span className="text-3xl">{isClean ? '✓' : '✗'}</span>
          <div>
            <p className={`text-lg font-bold ${isClean ? 'text-green-700' : 'text-red-700'}`}>
              {isClean ? 'Không phát hiện hallucination' : 'Phát hiện hallucination'}
            </p>
            <p className="text-xs text-gray-500 mt-0.5">
              Model: {result.checkpoint} · {result.device}
            </p>
          </div>
        </div>
      </div>

      {/* Metrics */}
      <div className="bg-white rounded-2xl shadow p-5 space-y-4">
        <p className="text-sm font-semibold text-gray-700">Chỉ số</p>

        <GaugeBar
          label="Tỉ lệ hỗ trợ (câu được xác nhận)"
          value={result.support_rate}
          color={result.support_rate >= 80 ? 'text-green-600' : 'text-yellow-600'}
        />
        <GaugeBar
          label="Tỉ lệ hallucination"
          value={result.hallucination_rate}
          color={result.hallucination_rate === 0 ? 'text-green-600' : 'text-red-600'}
        />

        {/* Sentence count */}
        {!result.has_hallucination && result.supported_count > 0 && (
          <p className="text-xs text-gray-500">
            {result.supported_count}/{result.total_sentences} câu có nguồn hỗ trợ từ bài báo
          </p>
        )}
      </div>

      {/* Error detail (hallucination case) */}
      {result.has_hallucination && (result.error_explanation || result.error_location) && (
        <div className="bg-white rounded-2xl shadow p-5 space-y-3">
          <p className="text-sm font-semibold text-gray-700">Chi tiết lỗi</p>

          {result.error_type && (
            <div className="flex gap-2">
              <span className="text-xs font-medium text-gray-400 w-20 shrink-0">Loại lỗi</span>
              <span className="text-xs font-semibold text-red-600">{result.error_type}</span>
            </div>
          )}
          {result.error_location && (
            <div className="flex gap-2">
              <span className="text-xs font-medium text-gray-400 w-20 shrink-0">Vị trí</span>
              <span className="text-xs text-gray-700">{result.error_location}</span>
            </div>
          )}
          {result.error_explanation && (
            <div className="flex gap-2">
              <span className="text-xs font-medium text-gray-400 w-20 shrink-0">Giải thích</span>
              <span className="text-xs text-gray-700">{result.error_explanation}</span>
            </div>
          )}
          {result.error_fix && (
            <div className="flex gap-2">
              <span className="text-xs font-medium text-gray-400 w-20 shrink-0">Sửa lỗi</span>
              <span className="text-xs text-green-700 font-medium">{result.error_fix}</span>
            </div>
          )}
        </div>
      )}

      {/* Raw output */}
      <details className="bg-white rounded-2xl shadow overflow-hidden">
        <summary className="px-5 py-3 text-xs font-medium text-gray-500 cursor-pointer hover:bg-gray-50 select-none">
          Xem output thô của model
        </summary>
        <pre className="px-5 pb-4 text-xs text-gray-600 whitespace-pre-wrap leading-relaxed border-t border-gray-100">
          {result.raw_output}
        </pre>
      </details>
    </div>
  )
}

// ── Main panel ────────────────────────────────────────────────────────────────
export default function ModelCheckPanel() {
  const [modelInfo,   setModelInfo]   = useState(null)
  const [document,    setDocument]    = useState('')
  const [summary,     setSummary]     = useState('')
  const [autoSum,     setAutoSum]     = useState(false)
  const [result,      setResult]      = useState(null)
  const [loading,     setLoading]     = useState(false)
  const [error,       setError]       = useState(null)

  useEffect(() => {
    getModelInfo().then(setModelInfo).catch(() => {})
  }, [])

  const handleAutoSummarize = async () => {
    if (!document.trim()) return
    setAutoSum(true)
    setError(null)
    try {
      const r = await summarize(document.trim())
      setSummary(r.summary)
    } catch (e) {
      setError('Tóm tắt thất bại: ' + (e?.response?.data?.detail || String(e)))
    } finally {
      setAutoSum(false)
    }
  }

  const handleCheck = async () => {
    if (!document.trim() || !summary.trim()) return
    setLoading(true)
    setResult(null)
    setError(null)
    try {
      const timeoutMs = 180000
      const timeoutPromise = new Promise((_, reject) =>
        setTimeout(() => reject(new Error('Model check timeout. Vui lòng thử lại.')), timeoutMs)
      )
      const r = await Promise.race([
        modelCheck(document.trim(), summary.trim()),
        timeoutPromise,
      ])
      setResult(r)
    } catch (e) {
      setError(e?.response?.data?.detail || String(e))
    } finally {
      setLoading(false)
    }
  }

  const docWords = document.split(/\s+/).filter(Boolean).length
  const canCheck = document.trim() && summary.trim() && modelInfo?.available

  return (
    <div className="max-w-3xl space-y-4">
      {/* Model badge */}
      <ModelBadge info={modelInfo} />

      {/* Input */}
      <div className="bg-white rounded-2xl shadow p-5 space-y-4">
        <p className="text-sm font-semibold text-gray-700">Kiểm tra bài báo</p>

        {/* Document */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-xs font-medium text-gray-500">Bài báo gốc</label>
            {docWords > 0 && (
              <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                docWords >= 300 && docWords <= 1000
                  ? 'bg-green-100 text-green-700'
                  : 'bg-yellow-100 text-yellow-700'
              }`}>
                {docWords} từ
              </span>
            )}
          </div>
          <textarea
            className="w-full h-36 p-3 border border-gray-300 rounded-lg text-sm
                       focus:outline-none focus:ring-2 focus:ring-blue-400 resize-none"
            placeholder="Dán nội dung bài báo vào đây…"
            value={document}
            onChange={(e) => { setDocument(e.target.value); setResult(null) }}
          />
        </div>

        {/* Summary */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-xs font-medium text-gray-500">Bản tóm tắt cần kiểm tra</label>
            <button
              onClick={handleAutoSummarize}
              disabled={autoSum || !document.trim()}
              className="text-xs text-blue-600 hover:text-blue-800 disabled:opacity-40 font-medium"
            >
              {autoSum ? 'Đang tóm tắt…' : 'Tự tóm tắt bằng Groq →'}
            </button>
          </div>
          <textarea
            className="w-full h-28 p-3 border border-gray-300 rounded-lg text-sm
                       focus:outline-none focus:ring-2 focus:ring-blue-400 resize-none"
            placeholder="Paste tóm tắt cần kiểm tra, hoặc bấm Tự tóm tắt…"
            value={summary}
            onChange={(e) => { setSummary(e.target.value); setResult(null) }}
          />
        </div>

        {error && (
          <p className="text-xs text-red-600 bg-red-50 rounded p-2">{error}</p>
        )}

        <button
          onClick={handleCheck}
          disabled={loading || !canCheck}
          className="w-full py-2.5 bg-indigo-600 text-white text-sm rounded-xl
                     hover:bg-indigo-700 disabled:opacity-50 font-semibold transition-colors"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
              Đang phân tích…
            </span>
          ) : 'Kiểm tra với Model'}
        </button>

        {!modelInfo?.available && (
          <p className="text-xs text-center text-gray-400">
            Cần train model trước ở tab <strong>Training</strong>.
          </p>
        )}
      </div>

      {/* Result */}
      {result && <ResultCard result={result} />}
    </div>
  )
}
