const MODEL_SHORT = {
  'qwen/qwen3-32b':                            'Qwen-32B',
  'llama-3.1-8b-instant':                      'Llama-8B',
  'meta-llama/llama-4-scout-17b-16e-instruct': 'Llama4-Scout',
}

function VerdictBadge({ verdict }) {
  const isOk = verdict === 'SUPPORTED' || verdict === 'YES'
  return (
    <span
      className={`text-xs font-bold px-2 py-0.5 rounded-full ${
        isOk
          ? 'bg-green-100 text-green-700'
          : verdict === 'ERROR'
          ? 'bg-gray-100 text-gray-500'
          : 'bg-red-100 text-red-700'
      }`}
    >
      {isOk ? '✓ HỢP LỆ' : verdict === 'ERROR' ? 'LỖI' : '✗ HALLUCINATION'}
    </span>
  )
}

function SentenceRow({ item, idx }) {
  return (
    <div className="border border-gray-200 rounded-xl p-4 mb-3">
      <div className="flex items-start gap-2 mb-2">
        <span className="text-xs bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded font-mono">
          #{idx + 1}
        </span>
        <p className="text-sm text-gray-800 flex-1">{item.summary_sentence}</p>
        <VerdictBadge verdict={item.verdict} />
      </div>

      {/* Vote table */}
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="bg-gray-50">
              <th className="text-left px-2 py-1 text-gray-500 font-medium border-b border-gray-200">
                Model
              </th>
              <th className="text-left px-2 py-1 text-gray-500 font-medium border-b border-gray-200">
                Kết quả
              </th>
              <th className="text-left px-2 py-1 text-gray-500 font-medium border-b border-gray-200">
                Lý do
              </th>
            </tr>
          </thead>
          <tbody>
            {item.votes?.map((v) => (
              <tr key={v.model} className="border-b border-gray-100 last:border-0">
                <td className="px-2 py-1.5 font-medium text-gray-600">
                  {MODEL_SHORT[v.model] || v.model}
                </td>
                <td className="px-2 py-1.5">
                  <span
                    className={`font-bold ${
                      v.verdict === 'YES'
                        ? 'text-green-600'
                        : v.verdict === 'ERROR'
                        ? 'text-gray-400'
                        : 'text-red-600'
                    }`}
                  >
                    {v.verdict === 'YES' ? 'YES' : v.verdict === 'ERROR' ? 'ERR' : 'NO'}
                  </span>
                </td>
                <td className="px-2 py-1.5 text-gray-500 max-w-xs truncate" title={v.reasoning}>
                  {v.reasoning?.slice(0, 120)}
                  {v.reasoning?.length > 120 ? '…' : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-2 text-xs text-gray-400">
        {item.supported_num}/{item.response_num} models đồng ý hợp lệ
      </div>
    </div>
  )
}

export default function VotingPanel({ evaluation }) {
  if (!evaluation) return null

  const { sentences, overall, errors } = evaluation

  return (
    <div className="bg-white rounded-2xl shadow p-6">
      <div className="flex items-center gap-3 mb-4">
        <h2 className="text-lg font-semibold text-gray-700 flex items-center gap-2">
          <span
            className={`w-3 h-3 rounded-full inline-block ${
              overall === 'OK' ? 'bg-green-400' : 'bg-red-400'
            }`}
          />
          Kết quả voting
        </h2>
        <span
          className={`ml-auto text-sm font-bold px-3 py-1 rounded-full ${
            overall === 'OK'
              ? 'bg-green-100 text-green-700'
              : overall === 'HAS_HALLUCINATION'
              ? 'bg-red-100 text-red-700'
              : 'bg-gray-100 text-gray-500'
          }`}
        >
          {overall === 'OK'
            ? 'Tóm tắt chính xác'
            : overall === 'HAS_HALLUCINATION'
            ? 'Có hallucination!'
            : overall}
        </span>
      </div>

      {sentences?.length === 0 && (
        <p className="text-sm text-gray-400 italic">Không có kết quả voting.</p>
      )}

      {sentences?.map((item, i) => (
        <SentenceRow key={i} item={item} idx={i} />
      ))}

      {errors?.length > 0 && (
        <div className="mt-3 p-3 bg-yellow-50 border border-yellow-200 rounded-lg text-xs text-yellow-700">
          <strong>Cảnh báo:</strong>{' '}
          {errors.map((e) => e.error).join(', ')}
        </div>
      )}
    </div>
  )
}
