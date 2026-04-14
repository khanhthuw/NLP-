const ERROR_COLORS = {
  'Entity Error':         'border-red-400 bg-red-50',
  'Predicate Error':      'border-orange-400 bg-orange-50',
  'Circumstance Error':   'border-yellow-400 bg-yellow-50',
  'Co-reference Error':   'border-purple-400 bg-purple-50',
  'Discourse Link Error': 'border-blue-400 bg-blue-50',
}

const BADGE_COLORS = {
  'Entity Error':         'bg-red-100 text-red-700',
  'Predicate Error':      'bg-orange-100 text-orange-700',
  'Circumstance Error':   'bg-yellow-100 text-yellow-700',
  'Co-reference Error':   'bg-purple-100 text-purple-700',
  'Discourse Link Error': 'bg-blue-100 text-blue-700',
}

function HallucinationCard({ item }) {
  const label   = item.error_type_label
  const result  = item.result
  const border  = ERROR_COLORS[label]  || 'border-gray-300 bg-gray-50'
  const badge   = BADGE_COLORS[label]  || 'bg-gray-100 text-gray-700'

  return (
    <div className={`rounded-xl border-l-4 p-4 ${border}`}>
      <div className="flex items-start justify-between gap-2 mb-2">
        <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${badge}`}>
          {label}
        </span>
      </div>

      {result ? (
        <>
          {result.modified_text && (
            <div className="mb-2">
              <span className="text-xs text-gray-500 font-medium">Câu bị lỗi:</span>
              <p className="text-sm text-gray-800 mt-0.5 italic">
                "{result.modified_text}"
              </p>
            </div>
          )}
          {result.wrong_information && (
            <div className="mb-2">
              <span className="text-xs text-gray-500 font-medium">Thông tin sai:</span>
              <p className="text-sm text-gray-700 mt-0.5">{result.wrong_information}</p>
            </div>
          )}
          {result.explanation && (
            <div>
              <span className="text-xs text-gray-500 font-medium">Giải thích:</span>
              <p className="text-sm text-gray-600 mt-0.5">{result.explanation}</p>
            </div>
          )}
          {result['wrong information'] && !result.wrong_information && (
            <div className="mb-2">
              <span className="text-xs text-gray-500 font-medium">Thông tin sai:</span>
              <p className="text-sm text-gray-700 mt-0.5">{result['wrong information']}</p>
            </div>
          )}
        </>
      ) : (
        <p className="text-sm text-gray-400 italic">Không tạo được dữ liệu lỗi.</p>
      )}
    </div>
  )
}

export default function HallucinationPanel({ hallucinations }) {
  if (!hallucinations) return null

  const items = Object.values(hallucinations)
  if (items.length === 0) return null

  return (
    <div className="bg-white rounded-2xl shadow p-6">
      <h2 className="text-lg font-semibold text-gray-700 mb-4 flex items-center gap-2">
        <span className="w-3 h-3 rounded-full bg-red-400 inline-block" />
        Hallucination đã tạo ({items.length} loại)
      </h2>
      <div className="grid grid-cols-1 gap-3">
        {items.map((item) => (
          <HallucinationCard key={item.error_type_key} item={item} />
        ))}
      </div>
    </div>
  )
}
