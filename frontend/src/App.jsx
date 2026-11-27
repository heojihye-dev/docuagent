import { useState } from 'react'
import Header from './components/Header'
import Sidebar from './components/Sidebar'
import ChatPanel from './components/ChatPanel'
import RightPanel from './components/RightPanel'

function App() {

  // 현재 선택된 AI 모델
  const [model, setModel] = useState('ollama')

  // 오른쪽 패널 열림/닫힘 상태
  const [isPanelOpen, setIsPanelOpen] = useState(true)

  //오른쪽 패널 파일명 변경
  const [selectedFile, setSelectedFile] = useState('')

  //chatId는 현재 대화의 번호 (처음에는 0으로 시작)
  const [chatId, setChatId] = useState(0)


  // 현재 서버에 등록된 PDF ID
  const [documentId, setDocumentId] = useState(null)

  // PDF 업로드 성공 시 실행
  function handleDocumentUploaded(document) {
    // 현재 PDF 이름 변경
    setSelectedFile(document.filename)

    // 현재 PDF의 고유 ID 저장
    setDocumentId(document.document_id)

    // 새 문서로 바뀌면 채팅 초기화
    setChatId((prev) => prev + 1)
  }

  // 버튼 클릭 시 패널 상태 변경
  function togglePanel() {
    setIsPanelOpen((prev) => !prev)
  }

  //버튼을 누를 때마다 대화 번호 1씩 증가
  function handleNewChat() {
    setChatId((prev) => prev + 1)
  }

  return (
    <div className="flex h-screen flex-col bg-slate-50">

      {/* 1. 상단 Header */}
      <Header
        model={model}
        onModelChange={setModel}
        isPanelOpen={isPanelOpen}
        onTogglePanel={togglePanel}
      />

      {/* 2. Header 아래 전체 영역 */}
      <div className="flex min-h-0 flex-1">

        {/* 왼쪽 문서 목록 */}
        <Sidebar 
          selectedFile={selectedFile}
          onFileChange={handleDocumentUploaded}
          onNewChat={handleNewChat}
        />

        {/* 가운데 채팅 영역 */}
        <ChatPanel key={chatId} />

        {/* 오른쪽 출처 패널 */}
        {isPanelOpen && (
          <RightPanel 
            model={model} 
            selectedFile={selectedFile}
          />
        )}

      </div>
    </div>
  )
}

export default App
