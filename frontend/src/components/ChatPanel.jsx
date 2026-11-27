import { useState } from 'react'

// ============================================================
// ChatPanel.jsx
//
// 역할
// 1. 사용자가 입력한 질문을 채팅창에 표시
// 2. 이전 대화 기록과 현재 질문을 FastAPI 서버에 전송
// 3. Ollama(Qwen3.5)가 생성한 답변 표시
// 4. API 요청 중 로딩 상태 관리
// 5. Enter 전송 / Shift + Enter 줄바꿈 처리
//
// 현재 구현 단계
// - 일반 AI 대화 및 이전 대화 기억 기능
// - PDF 검색 기능은 아직 연결되지 않음
//
// 참고
// 대화 기록은 React 메모리에 저장되므로
// 브라우저를 새로고침하면 초기화됨
// ============================================================

function ChatPanel() {

  // ----------------------------------------------------------
  // 1. React 상태(State) 관리
  // ----------------------------------------------------------

  // 사용자가 입력창에 작성 중인 텍스트
  const [input, setInput] = useState('')

  // 현재 채팅창에 표시되는 메시지 배열
  // 초기값 []는 대화가 없는 상태
  const [messages, setMessages] = useState([])

  // AI 응답 생성 여부
  // false: 질문을 입력할 수 있는 상태
  // true: AI 응답을 기다리는 상태
  const [isLoading, setIsLoading] = useState(false)


  // ----------------------------------------------------------
  // 2. 질문 전송 함수
  // ----------------------------------------------------------

  // async:
  // FastAPI 서버의 응답을 기다리는 비동기 함수
  async function handleSend() {

    // --------------------------------------------------------
    // 2-1. 사용자 입력 확인
    // --------------------------------------------------------

    // trim():
    // 문자열 앞뒤의 불필요한 공백과 줄바꿈 제거
    const question = input.trim()

    // 입력된 질문이 없거나 AI 응답을 기다리는 중이면
    // 새로운 요청을 보내지 않음
    if (!question || isLoading) return


    // --------------------------------------------------------
    // 2-2. 사용자 메시지 객체 생성
    // --------------------------------------------------------

    const userMessage = {

      // 각 메시지를 구분하기 위한 고유 ID
      id: crypto.randomUUID(),

      // 메시지 작성자
      role: 'user',

      // 사용자가 입력한 질문
      text: question,
    }


    // --------------------------------------------------------
    // 2-3. 이전 대화 기록 생성
    // --------------------------------------------------------

    // React에서 사용하는 메시지 데이터 형식:
    //
    // {
    //   id: '고유 ID',
    //   role: 'user' 또는 'assistant',
    //   text: '메시지 내용',
    //   source: ''
    // }
    //
    // FastAPI에 전달할 메시지 데이터 형식:
    //
    // {
    //   role: 'user' 또는 'assistant',
    //   content: '메시지 내용'
    // }
    //
    // 따라서 기존 메시지를 FastAPI 형식으로 변환해야 함

    const previousMessages = messages

      // filter():
      // 조건에 맞는 메시지만 선택
      //
      // isError가 true인 메시지는
      // 실제 AI 답변이 아니라 오류 안내이므로 제외
      .filter((message) => !message.isError)

      // map():
      // 배열의 각 메시지를 새로운 객체로 변환
      //
      // React의 text -> FastAPI의 content로 변경
      .map((message) => ({
        role: message.role,
        content: message.text,
      }))


    // --------------------------------------------------------
    // 2-4. 이전 대화 + 현재 질문 결합
    // --------------------------------------------------------

    // ...previousMessages:
    // 기존 대화 목록의 모든 요소를 새로운 배열에 복사
    //
    // 마지막에 현재 사용자 질문을 추가
    const conversation = [
      ...previousMessages,
      {
        role: 'user',
        content: question,
      },
    ]
    // FastAPI에 전달할 전체 대화 기록 확인
    console.log('전송할 대화 기록:', conversation)


    // --------------------------------------------------------
    // 2-5. 사용자 질문을 채팅창에 먼저 표시
    // --------------------------------------------------------

    // 기존 메시지 배열 끝에 사용자 메시지 추가
    //
    // prev: 변경 전 메시지 배열
    // ...prev: 기존 배열의 모든 요소 복사
    setMessages((prev) => [...prev, userMessage])

    // 전송 후 입력창 비우기
    setInput('')

    // AI 응답 생성 중으로 상태 변경
    setIsLoading(true)


    // --------------------------------------------------------
    // 2-6. FastAPI 서버에 대화 기록 전송
    // --------------------------------------------------------

    try {

      // fetch():
      // 브라우저에서 HTTP 요청을 보내는 함수
      //
      // Java의 WebClient를 사용해
      // POST 요청을 보내는 것과 비슷한 역할
      const response = await fetch(
        'http://127.0.0.1:8000/api/chat',
        {
          // HTTP 요청 방식
          method: 'POST',

          // 요청 데이터가 JSON 형식임을 서버에 알림
          headers: {
            'Content-Type': 'application/json',
          },

          // JavaScript 객체를 JSON 문자열로 변환
          //
          // 기존:
          // {
          //   "message": "안녕하세요"
          // }
          //
          // 변경:
          // {
          //   "messages": [
          //     {"role": "user", "content": "안녕하세요"},
          //     {"role": "assistant", "content": "반갑습니다"},
          //     {"role": "user", "content": "내가 뭐라고 했지?"}
          //   ]
          // }
          //
          // 이제 이전 대화 내용도 서버에 함께 전달
          body: JSON.stringify({
            messages: conversation,
          }),
        }
      )


      // ------------------------------------------------------
      // 2-7. FastAPI 응답 처리
      // ------------------------------------------------------

      // await:
      // 비동기 작업이 완료될 때까지 현재 함수의 실행을 대기
      //
      // response.json():
      // JSON 응답을 JavaScript 객체로 변환
      const data = await response.json()

      // response.ok:
      // HTTP 응답 상태가 200~299이면 true
      //
      // 정상 응답이 아니면 오류 발생
      if (!response.ok) {
        throw new Error(data.detail || '서버 오류')
      }


      // ------------------------------------------------------
      // 2-8. AI 답변 객체 생성
      // ------------------------------------------------------

      const aiMessage = {

        // AI 메시지를 구분하는 고유 ID
        id: crypto.randomUUID(),

        // 메시지 작성자: AI
        role: 'assistant',

        // FastAPI에서 받은 실제 AI 답변
        text: data.answer,

        // PDF 검색 기능이 연결되지 않았으므로
        // 현재 출처 정보는 없음
        source: '',
      }

      // 기존 대화 목록 끝에 AI 답변 추가
      setMessages((prev) => [...prev, aiMessage])


    // --------------------------------------------------------
    // 2-9. 오류 처리
    // --------------------------------------------------------

    } catch (error) {

      // FastAPI 연결 실패, HTTP 오류 등이 발생한 경우
      // 채팅창에 오류 메시지 출력
      const errorMessage = {
        id: crypto.randomUUID(),

        role: 'assistant',

        text: `오류가 발생했습니다: ${error.message}`,

        source: '',

        // 실제 AI 답변이 아닌 오류 안내 메시지
        // 다음 질문을 보낼 때 대화 기록에서 제외됨
        isError: true,
      }

      setMessages((prev) => [...prev, errorMessage])


    // --------------------------------------------------------
    // 2-10. 요청 종료 처리
    // --------------------------------------------------------

    } finally {

      // 요청 성공 또는 실패와 관계없이 실행
      //
      // AI 응답 생성 중 상태를 해제하여
      // 사용자가 다음 질문을 전송할 수 있도록 함
      setIsLoading(false)
    }
  }


  // ----------------------------------------------------------
  // 3. 키보드 입력 처리
  // ----------------------------------------------------------

  function handleKeyDown(event) {

    // 한글 입력 조합 중에는 Enter를 전송으로 처리하지 않음
    if (event.nativeEvent.isComposing) return

    // Enter: 질문 전송
    // Shift + Enter: 줄바꿈
    if (event.key === 'Enter' && !event.shiftKey) {

      // textarea의 기본 Enter 줄바꿈 동작 방지
      event.preventDefault()

      // 질문 전송 함수 실행
      handleSend()
    }
  }


  // ----------------------------------------------------------
  // 4. 채팅 화면 UI
  // ----------------------------------------------------------

  return (
    <main className="flex min-w-0 flex-1 flex-col bg-white">

      {/* 상단 제목 영역 */}
      <div className="border-b border-slate-200 px-7 py-4">
        <h2 className="text-base font-semibold text-slate-900">
          문서 분석 채팅
        </h2>
      </div>


      {/* ----------------------------------------------------
          4-1. 채팅 메시지 목록
      ---------------------------------------------------- */}
      <div className="min-h-0 flex-1 overflow-y-auto px-7 py-6">

        <div className="mx-auto flex max-w-3xl flex-col gap-6">

          {/* 대화 기록이 없으면 안내 문구 표시 */}
          {messages.length === 0 && (
            <div className="py-20 text-center">

              <h3 className="text-xl font-semibold text-slate-800">
                무엇을 도와드릴까요?
              </h3>

              <p className="mt-3 text-sm text-slate-500">
                질문을 입력해 보세요.
              </p>

            </div>
          )}


          {/* 메시지 배열을 순회하면서 화면에 출력 */}
          {messages.map((message) => (

            <div
              key={message.id}
              className={
                // 사용자 메시지는 오른쪽 정렬
                // AI 메시지는 왼쪽 정렬
                message.role === 'user'
                  ? 'flex justify-end'
                  : 'flex justify-start'
              }
            >

              {message.role === 'user' ? (

                /* 사용자 메시지 */
                <div className="max-w-[75%] whitespace-pre-wrap rounded-2xl rounded-tr-sm bg-slate-900 px-4 py-3 text-sm leading-relaxed text-white">
                  {message.text}
                </div>

              ) : (

                /* AI 메시지 */
                <div className="flex max-w-[88%] items-start gap-3">

                  {/* AI 아이콘 */}
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-xs font-bold text-white">
                    AI
                  </div>

                  <div className="flex flex-col gap-2">

                    {/* AI 답변 출력 */}
                    <div className="whitespace-pre-wrap rounded-2xl rounded-tl-sm border border-slate-200 bg-slate-50 px-4 py-3 text-sm leading-relaxed text-slate-800">
                      {message.text}
                    </div>

                    {/* PDF 출처가 있을 때만 표시 */}
                    {message.source && (
                      <div className="text-xs font-medium text-indigo-600">
                        📖 {message.source}
                      </div>
                    )}

                  </div>
                </div>
              )}

            </div>
          ))}


          {/* AI가 답변을 생성하는 동안 표시 */}
          {isLoading && (
            <div className="flex items-center gap-3 text-sm text-slate-500">

              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-xs font-bold text-white">
                AI
              </div>

              답변을 생성하고 있습니다...

            </div>
          )}

        </div>
      </div>


      {/* ----------------------------------------------------
          4-2. 질문 입력창
      ---------------------------------------------------- */}
      <div className="border-t border-slate-200 bg-white px-7 py-5">

        <div className="mx-auto max-w-3xl">

          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3">

            {/* 사용자 질문 입력 */}
            <textarea
              value={input}

              // 입력값이 변경될 때마다 상태 업데이트
              onChange={(event) => setInput(event.target.value)}

              // Enter 전송 / Shift + Enter 줄바꿈
              onKeyDown={handleKeyDown}

              rows={2}
              placeholder="질문을 입력하세요..."

              className="w-full resize-none bg-transparent px-2 py-1 text-sm text-slate-800 outline-none placeholder:text-slate-400"
            />


            {/* 전송 버튼 */}
            <div className="mt-2 flex justify-end border-t border-slate-200 pt-2">

              <button
                type="button"

                // 버튼 클릭 시 질문 전송
                onClick={handleSend}

                // 입력값이 없거나 AI 응답 생성 중이면 비활성화
                disabled={!input.trim() || isLoading}

                className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {/* 요청 상태에 따라 버튼 문구 변경 */}
                {isLoading ? 'AI 응답 생성 중...' : '전송 ↑'}
              </button>

            </div>

          </div>


          {/* 하단 안내 문구 */}
          <p className="mt-2 text-center text-xs text-slate-400">
            현재는 일반 AI 대화 단계입니다. PDF 검색 기능은 개발 예정입니다.
          </p>

        </div>
      </div>

    </main>
  )
}

export default ChatPanel