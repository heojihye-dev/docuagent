import { useRef, useState } from 'react'

function Sidebar({ selectedFile, onFileChange, onNewChat }) {
  // 숨겨진 파일 선택창을 연결
  const fileInputRef = useRef(null)

  // PDF 업로드 진행 여부
  const [isUploading, setIsUploading] = useState(false)

  // PDF 업로드 오류 메시지
  const [uploadError, setUploadError] = useState('')

  // PDF를 선택하면 FastAPI 서버에 업로드
  async function handleFileChange(event) {
    // 선택한 첫 번째 파일 가져오기
    const file = event.target.files?.[0]

    if (!file || isUploading) return

    // 같은 파일도 다시 선택할 수 있도록 초기화
    event.target.value = ''

    // PDF 확장자 검사
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setUploadError('PDF 파일만 업로드할 수 있습니다.')
      return
    }

    // 파일 크기 검사
    if (file.size > 20 * 1024 * 1024) {
      setUploadError('파일 크기는 20MB 이하여야 합니다.')
      return
    }

    // 업로드 상태 설정
    setIsUploading(true)
    setUploadError('')

    try {
      // 파일 업로드용 데이터 생성
      const formData = new FormData()

      // file이라는 이름으로 PDF 추가
      formData.append('file', file)

      // FastAPI에 PDF 파일 전송
      const response = await fetch(
        'http://127.0.0.1:8000/api/documents/upload',
        {
          method: 'POST',
          body: formData,
        }
      )

      // 서버 응답 JSON 변환
      const data = await response.json()

      // 업로드 실패 시 오류 발생
      if (!response.ok) {
        throw new Error(data.detail || 'PDF 업로드 실패')
      }

      // 업로드 성공 후 App에 문서 정보 전달
      onFileChange(data)

    } catch (error) {
      // 오류 메시지 표시
      setUploadError(error.message)

    } finally {
      // 업로드 상태 해제
      setIsUploading(false)
    }
  }

  return (
    <aside className="flex w-64 shrink-0 flex-col gap-6 overflow-y-auto border-r border-slate-200 bg-white p-4">

      {/* 새 대화 버튼 */}
      <button
        type="button"
        onClick={onNewChat}
        className="rounded-xl bg-slate-900 px-4 py-3 text-sm font-medium text-white hover:bg-slate-800"
      >
        + 새 대화
      </button>

      {/* PDF 문서 관리 */}
      <section>
        <h2 className="mb-3 text-xs font-semibold text-slate-500">
          내 문서
        </h2>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          onChange={handleFileChange}
          className="hidden"
        />

        {/* PDF 업로드 버튼 */}
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={isUploading}
          className="flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed border-slate-200 p-5 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span className="text-xl">↑</span>

          <span className="font-medium">
            {isUploading ? '업로드 중...' : 'PDF 업로드'}
          </span>

          <span className="text-xs text-slate-400">
            클릭하여 파일 선택
          </span>
        </button>


        {/* 업로드 실패 메시지 표시 */}
        {uploadError && (
          <p className="mt-2 text-xs text-red-600">
            {uploadError}
          </p>
        )}


        {selectedFile && (
          <div className="mt-3 rounded-xl bg-slate-100 p-3">
            <p className="break-all text-sm font-medium">
              📄 {selectedFile}
            </p>
            <p className="mt-1 text-xs text-emerald-600">
              업로드 완료
            </p>
          </div>
        )}
      </section>

      {/* 최근 대화 */}
      <section className="border-t border-slate-200 pt-5">
        <h2 className="mb-3 text-xs font-semibold text-slate-500">
          최근 대화
        </h2>

        <div className="space-y-1 text-sm">
          <div className="rounded-lg bg-slate-100 px-3 py-2">
            NAK 오류 처리
          </div>

          <div className="rounded-lg px-3 py-2 text-slate-500">
            TDAH 구조 분석
          </div>

          <div className="rounded-lg px-3 py-2 text-slate-500">
            CRC 검증
          </div>
        </div>
      </section>

    </aside>
  )
}

export default Sidebar
