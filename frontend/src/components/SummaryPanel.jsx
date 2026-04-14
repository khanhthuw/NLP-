export default function SummaryPanel({ summary }) {
  if (!summary) return null

  return (
    <div className="bg-white rounded-2xl shadow p-6">
      <h2 className="text-lg font-semibold text-gray-700 mb-3 flex items-center gap-2">
        <span className="w-3 h-3 rounded-full bg-green-400 inline-block" />
        Bản tóm tắt
        <span className="ml-auto text-xs text-gray-400 font-normal">
          {summary.split(/\s+/).filter(Boolean).length} từ
        </span>
      </h2>
      <p className="text-gray-800 leading-relaxed text-sm whitespace-pre-wrap">
        {summary}
      </p>
    </div>
  )
}
