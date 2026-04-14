import { useState } from 'react'

export default function ArticleInput({ onSubmit, loading }) {
  const [text, setText] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    if (text.trim()) onSubmit(text.trim())
  }

  return (
    <div className="bg-white rounded-2xl shadow p-6">
      <h2 className="text-lg font-semibold text-gray-700 mb-3">
        Nhập bài báo
      </h2>
      <form onSubmit={handleSubmit}>
        <textarea
          className="w-full h-56 p-3 border border-gray-300 rounded-lg text-sm
                     focus:outline-none focus:ring-2 focus:ring-blue-400 resize-y"
          placeholder="Dán nội dung bài báo Thanh Niên vào đây…&#10;(có thể gồm header TIÊU ĐỀ / THỜI GIAN / NGUỒN hoặc chỉ nội dung)"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <div className="mt-3 flex items-center gap-3">
          <button
            type="submit"
            disabled={loading || !text.trim()}
            className="px-5 py-2 bg-blue-600 text-white rounded-lg font-medium
                       hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed
                       transition-colors"
          >
            {loading ? 'Đang xử lý…' : 'Chạy Pipeline'}
          </button>
          {text && (
            <span className="text-xs text-gray-400">
              ~{text.split(/\s+/).filter(Boolean).length} từ
            </span>
          )}
        </div>
      </form>
    </div>
  )
}
