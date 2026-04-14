import { useState, useEffect, useRef } from 'react'
import { startTraining, getTrainingStatus } from '../api/client'

function StatusBadge({ status }) {
  const map = {
    idle:    'bg-gray-100 text-gray-500',
    running: 'bg-blue-100 text-blue-600 animate-pulse',
    done:    'bg-green-100 text-green-700',
    error:   'bg-red-100 text-red-700',
  }
  return (
    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${map[status] || map.idle}`}>
      {status}
    </span>
  )
}

export default function TrainingPanel() {
  const [trnState, setTrnState] = useState({ status: 'idle', log: '' })
  const [loading,  setLoading]  = useState(false)
  const pollRef  = useRef(null)
  const logRef   = useRef(null)

  // Auto-scroll log to bottom when new lines arrive
  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight
  }, [trnState.log])

  const poll = async () => {
    try {
      const trn = await getTrainingStatus()
      setTrnState(trn)
      if (trn.status === 'running') {
        pollRef.current = setTimeout(poll, 3000)  // 3s while running
      }
    } catch (_) {}
  }

  useEffect(() => {
    poll()
    return () => clearTimeout(pollRef.current)
  }, [])

  const handleStartTraining = async () => {
    setLoading(true)
    try {
      await startTraining()
      setTrnState({ status: 'running', log: 'Đang khởi động…' })
      pollRef.current = setTimeout(poll, 3000)
    } catch (e) {
      setTrnState({ status: 'error', log: e?.response?.data?.detail || String(e) })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-2xl space-y-4">
      {/* Info */}
      <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 text-sm text-blue-700">
        <p className="font-medium mb-1">Luồng training</p>
        <ol className="list-decimal list-inside space-y-1 text-xs">
          <li>Vào tab <strong>Dataset</strong> → upload bài → review → duyệt hallucination</li>
          <li>Bấm <strong>Build SFT</strong> trong tab Dataset → tạo file JSONL</li>
          <li>Quay lại đây → bấm <strong>Bắt đầu Training</strong></li>
        </ol>
      </div>

      {/* Training card */}
      <div className="bg-white rounded-2xl shadow p-6">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="text-base font-semibold text-gray-700">
              SFT Training — Qwen2.5-1.5B-Instruct
            </h2>
            <p className="text-xs text-gray-400 mt-0.5">
              Fine-tune nhận biết hallucination từ dataset đã duyệt. Cần GPU.
            </p>
          </div>
          <StatusBadge status={trnState.status} />
        </div>

        {trnState.log && (
          <pre
            ref={logRef}
            className="text-xs bg-gray-900 text-green-400 rounded-lg p-3 mb-4
                       overflow-y-auto whitespace-pre-wrap h-64 font-mono"
          >
            {trnState.log}
          </pre>
        )}

        <button
          onClick={handleStartTraining}
          disabled={loading || trnState.status === 'running'}
          className="px-5 py-2 bg-purple-600 text-white text-sm rounded-lg
                     hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed
                     font-medium transition-colors"
        >
          {trnState.status === 'running' ? 'Đang training…' : 'Bắt đầu Training'}
        </button>
      </div>
    </div>
  )
}
