# DocuAgent

PDF 문서를 업로드하고, 문서 내용을 근거로 질문에 답하는 로컬 LLM 기반 문서 Q&A 에이전트.

## 기술 스택

| 영역 | 기술 |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS |
| Backend | FastAPI, pdfplumber |
| LLM | Ollama + Qwen3.5 4B (로컬) |

## 현재 진행 상황

- [x] 채팅 UI ↔ FastAPI ↔ Ollama 연결 (대화 기록 포함)
- [x] PDF 업로드 (형식·크기 검증)
- [x] 페이지별 텍스트·표 추출 (좌표 정렬, 병합 셀 채우기, 목차 라벨 분리)
- [x] 청킹 (섹션 제목 단위 본문 / 표 단위 / 페이지를 넘어가는 표 합치기)
- [ ] 임베딩 (bge-m3)
- [ ] 벡터 검색 → 근거 기반 답변 (RAG)
- [ ] LLM Provider 추상화 (로컬 / 상용 API 교체)
- [ ] 평가셋 기반 모델 비교

### 나중에 할 일 (백로그)

**파서 확장**
- [ ] 범용 파서(Docling) 비교 테스트 → Parser 인터페이스로 분리 (범용 / HWP 규격서 특화)
- [ ] Word, PPT, Excel 원본 지원 / HWP 원본 지원
- [ ] 2단 레이아웃, 선 없는 표, 스캔본(OCR) 대응
- [ ] 파싱 품질 검사 (글자 수 이상, "인쇄"로 만든 PDF 감지 → 재업로드 안내)

**보안 등급별 처리**
- [ ] 문서에 보안등급 필드 (기밀 / 일반 / 공개) — 현재는 전부 기밀(로컬)로 처리
- [ ] 일반·공개 등급은 외부 AI API 사용 옵션
- [ ] 임베딩은 모든 등급에서 로컬 bge-m3로 통일
- [ ] 질문 시점 라우팅: 검색 결과에 기밀 문서가 섞이면 로컬 LLM으로 답변

## 파서 지원 범위 (현재)

| 문서 유형 | 상태 |
|---|---|
| 1단 텍스트 PDF, 선이 있는 표 | ✅ 지원 |
| HWP에서 만든 PDF ("PDF로 저장" / "인쇄" 모두) | ✅ 지원 (두 방식 결과 일치율 98.5%) |
| 페이지 높이의 절반이 넘는 큰 표 | ✅ 지원 (표 밖 본문 유실 방지) |
| 선 없는 표 | 🟡 텍스트로만 추출 |
| 2단 레이아웃 | ❌ 미지원 (좌우 단이 섞임) |
| 스캔본 (이미지 PDF) | ❌ 미지원 (OCR 필요) |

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
| GET | `/api/documents/{id}/pages` | 페이지별 본문·표(Markdown)·목차 라벨 추출 |
| GET | `/api/documents/{id}/chunks` | 검색용 조각 (섹션 경로·페이지·보안등급 포함) |
