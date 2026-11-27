function Header({ model, onModelChange, isPanelOpen, onTogglePanel }) {
  return (
    <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-6">

      {/* 왼쪽: 서비스 로고 */}
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-white font-bold">
          D
        </div>

        <h1 className="text-lg font-bold text-slate-900">
          DocuAgent
        </h1>
      </div>

      {/* 오른쪽: 모델 선택 + 패널 버튼 */}
      <div className="flex items-center gap-3">

        <select
          value={model}
          onChange={(event) => onModelChange(event.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="ollama">Qwen3.5 4B · Ollama</option>
          <option value="openai">외부 LLM API</option>
        </select>

        <button
          type="button"
          onClick={onTogglePanel}
          aria-label={isPanelOpen ? "오른쪽 패널 닫기" : "오른쪽 패널 열기"}
          aria-expanded={isPanelOpen}
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm hover:bg-slate-100"
        >
          {isPanelOpen ? "패널 닫기" : "패널 열기"}
        </button>

      </div>
    </header>
  )
}

export default Header