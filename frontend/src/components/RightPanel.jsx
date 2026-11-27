import { useState } from 'react'

function RightPanel({ model, selectedFile }) {
  // 원문 조각 펼침 / 접힘 상태
  const [showExcerpt, setShowExcerpt] = useState(false)

  // 모델에 따라 표시할 정보 결정
  const modelInfo = {
    ollama: {
      name: 'qwen3.5:4b',
      location: '내 PC · Ollama',
    },
    openai: {
      name: '외부 LLM API',
      location: '클라우드',
    },
  }

  const currentModel = modelInfo[model] ?? modelInfo.ollama

  // Agent 실행 기록 예시 데이터
  const steps = [
    {
      id: 1,
      name: '질문 분석',
      detail: '규격 관련 질문으로 분류',
    },
    {
      id: 2,
      name: '문서 검색',
      detail: 'PDF 관련 내용 검색',
    },
    {
      id: 3,
      name: '답변 생성',
      detail: '검색 결과로 답변 생성',
    },
  ]

  return (
    <aside className="flex w-72 shrink-0 flex-col gap-6 overflow-y-auto border-l border-slate-200 bg-white p-5">

      {/* ① 문서 및 모델 정보 */}
      <section>
        <h2 className="mb-4 text-sm font-semibold text-slate-900">
          문서 및 실행 정보
        </h2>

        <div className="space-y-3 text-sm">
          <div className="flex justify-between gap-3">
            <span className="text-slate-500">현재 문서</span>
            <span className="font-medium">
                {selectedFile || '선택된 문서 없음'}
            </span>
          </div>

          <div className="flex justify-between gap-3">
            <span className="text-slate-500">답변 모델</span>
            <span className="font-medium">{currentModel.name}</span>
          </div>

          <div className="flex justify-between gap-3">
            <span className="text-slate-500">검색 모델</span>
            <span className="font-medium">bge-m3</span>
          </div>

          <div className="flex justify-between gap-3">
            <span className="text-slate-500">실행 위치</span>
            <span className="text-right text-xs text-slate-600">
              {currentModel.location}
            </span>
          </div>
        </div>
      </section>

      {/* ② 답변 출처 */}
      <section className="border-t border-slate-200 pt-5">
        <h2 className="mb-3 text-sm font-semibold text-slate-900">
          답변 출처
        </h2>

        <div className="overflow-hidden rounded-xl border border-slate-200">

          <div className="p-3">
            <p className="text-sm font-medium">
              2페이지 · 오류 처리
            </p>
            <p className="mt-1 text-xs text-slate-500">
              protocol.pdf · 예시 데이터
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowExcerpt((prev) => !prev)}
            aria-expanded={showExcerpt}
            className="flex w-full items-center justify-between bg-indigo-50 px-3 py-2 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
          >
            <span>
              원문 조각 {showExcerpt ? '접기' : '보기'}
            </span>
            <span>{showExcerpt ? '▲' : '▼'}</span>
          </button>

          {showExcerpt && (
            <p className="border-t border-slate-200 p-3 text-xs leading-relaxed text-slate-700">
              게이트웨이는 NAK 수신 후 1회 재시도하고,
              다시 NAK를 수신하면 전송실패로 처리한 뒤
              다음 자료를 전송합니다.
            </p>
          )}
        </div>
      </section>

      {/* ③ Agent 실행 기록 */}
      <section className="border-t border-slate-200 pt-5">
        <h2 className="mb-4 text-sm font-semibold text-slate-900">
          Agent 실행 기록
        </h2>

        <div className="space-y-4">
          {steps.map((step) => (
            <div key={step.id} className="flex items-start gap-3">
              <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-xs text-emerald-700">
                ✓
              </div>

              <div>
                <p className="text-sm font-medium text-slate-800">
                  {step.name}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {step.detail}
                </p>
              </div>
            </div>
          ))}
        </div>
      </section>

    </aside>
  )
}

export default RightPanel
