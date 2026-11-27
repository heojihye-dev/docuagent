# DocuAgent

PDF 문서를 업로드하고, 문서 내용을 근거로 질문에 답하는 로컬 LLM 기반 문서 Q&A 에이전트.

## 기술 스택

| 영역 | 기술 |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS |
| Backend | FastAPI, PyMuPDF |
| LLM | Ollama + Qwen3.5 4B (로컬) |

## 현재 진행 상황

- [x] 채팅 UI ↔ FastAPI ↔ Ollama 연결 (대화 기록 포함)
- [x] PDF 업로드 (형식·크기 검증)
- [x] 페이지별 텍스트 추출, 본문 영역 자동 감지
- [ ] 텍스트 청킹 + 임베딩
- [ ] 벡터 검색 → 근거 기반 답변 (RAG)
- [ ] LLM Provider 추상화 (로컬 / 상용 API 교체)
- [ ] 평가셋 기반 모델 비교

## 실행 방법

### 사전 준비
- Python 3.12+
- Node.js 20+
- [Ollama](https://ollama.com) 설치 후 모델 다운로드
  ```bash
  ollama pull qwen3.5:4b
  ```

### Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
→ http://127.0.0.1:8000/docs

### Frontend
```bash
cd frontend
npm ci
npm run dev
```
→ http://localhost:5173

## API

| Method | Path | 설명 |
|---|---|---|
| POST | `/api/chat` | 대화 기록 기반 답변 |
| POST | `/api/documents/upload` | PDF 업로드 |
| GET | `/api/documents/{id}/pages` | 페이지별 텍스트 |
| GET | `/api/documents/{id}/inspect` | 추출 품질 비교 (블록·표) |
| GET | `/api/documents/{id}/auto-extract` | 본문 영역 자동 감지 |
