# ============================================================
# DocuAgent - FastAPI 백엔드
#
# 역할
# 1. React에서 현재 대화 기록을 전달받는다.
# 2. 대화 기록을 Ollama에 전달한다.
# 3. Qwen3.5가 이전 대화를 참고하여 답변한다.
# 4. 생성한 답변을 React에 JSON으로 반환한다.
#
# 현재는 대화 기록을 DB에 저장하지 않는다.
# PDF 검색 및 LangGraph는 아직 연결되지 않았다.
# ============================================================

import httpx

from pathlib import Path
from uuid import uuid4
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal
import pymupdf  # PDF 페이지별 텍스트 추출
import pdfplumber  # 텍스트/표 추출 (글자를 좌표순으로 조립 → HWP→PDF 순서 깨짐 없음)
from pdf_parser import page_to_markdown  # 사이드 라벨 분리, 병합 셀 채우기, 다단 헤더 평탄화


# ------------------------------------------------------------
# 1. FastAPI 서버 생성
# ------------------------------------------------------------

app = FastAPI(title="DocuAgent API")

# PDF 저장 경로
UPLOAD_DIR = Path(__file__).resolve().parent / "uploads"

# 업로드 가능한 최대 크기: 20MB
MAX_FILE_SIZE = 20 * 1024 * 1024

# 업로드 폴더가 없으면 생성
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)



# ------------------------------------------------------------
# 2. CORS 설정
# ------------------------------------------------------------

# React 개발 서버에서 FastAPI를 호출할 수 있도록 허용
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


# ------------------------------------------------------------
# 3. 채팅 메시지 DTO
# ------------------------------------------------------------

# Ollama에 전달할 대화 메시지 하나의 구조
#
# 예시:
# {
#     "role": "user",
#     "content": "안녕하세요."
# }
#
# Literal:
# role에 user 또는 assistant만 허용
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


# ------------------------------------------------------------
# 4. API 요청 DTO
# ------------------------------------------------------------

# React에서 메시지 배열을 전달받음
#
# 예시:
# {
#     "messages": [
#         {"role": "user", "content": "안녕"},
#         {"role": "assistant", "content": "안녕하세요"},
#         {"role": "user", "content": "방금 뭐라고 했지?"}
#     ]
# }
class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)


# ------------------------------------------------------------
# 5. API 응답 DTO
# ------------------------------------------------------------

class ChatResponse(BaseModel):
    answer: str
    model: str


# ------------------------------------------------------------
# 6. 서버 상태 확인 API
# ------------------------------------------------------------

@app.get("/")
def home():
    return {"message": "DocuAgent API is running"}


# ------------------------------------------------------------
# 7. AI 채팅 API
# ------------------------------------------------------------

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

    # 마지막 메시지가 사용자 질문인지 확인
    if request.messages[-1].role != "user":
        raise HTTPException(
            status_code=400,
            detail="마지막 메시지는 사용자 질문이어야 합니다.",
        )

    # --------------------------------------------------------
    # 7-1. 시스템 메시지 생성
    # --------------------------------------------------------

    # 사용자가 입력한 대화와 별개로
    # AI의 기본 역할을 설정
    system_message = {
        "role": "system",
        "content": (
            "당신은 DocuAgent의 AI 어시스턴트입니다. "
            "현재 요청에는 이전 대화와 최신 질문이 시간순으로 포함되어 있습니다. "
            "사용자가 이전에 제공한 정보를 물으면 대화 기록에서 해당 정보를 찾아 답하세요. "
            "대화 기록에 존재하는 정보에 대해서는 기억할 수 없다고 설명하지 마세요. "
            "기록에 없는 정보는 추측하지 마세요. "
            "간단한 사실 확인 질문에는 짧고 직접적으로 답하세요. "
            "현재 PDF 검색 기능은 연결되지 않았습니다. "
            "PDF 원문을 확인했다고 주장하거나 출처를 만들어내지 마세요."
        ),
    }

    # --------------------------------------------------------
    # 7-2. React의 대화 기록을 Ollama 형식으로 변환
    # --------------------------------------------------------

    # model_dump():
    # Pydantic 객체를 Python 딕셔너리로 변환
    #
    # Ollama가 처리할 메시지 목록:
    # system 메시지 + 이전 대화 + 현재 질문
    conversation = [
        system_message,
        *[
            message.model_dump()
            for message in request.messages
        ],
    ]

    # --------------------------------------------------------
    # 7-3. Ollama 요청 데이터
    # --------------------------------------------------------

    payload = {
        "model": "qwen3.5:4b",
        "messages": conversation,

        # AI 답변을 한 번에 받기
        "stream": False,

        # 별도 추론 모드 비활성화
        "think": False,
    }

    # --------------------------------------------------------
    # 7-4. Ollama 호출
    # --------------------------------------------------------

    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(
                "http://127.0.0.1:11434/api/chat",
                json=payload,
            )

            # Ollama가 HTTP 오류를 반환했는지 확인
            response.raise_for_status()

        # JSON 응답을 Python 딕셔너리로 변환
        data = response.json()

        # AI가 생성한 실제 답변 추출
        answer = data.get("message", {}).get("content", "").strip()

        # 정상적인 답변이 없을 때 오류 반환
        if not answer:
            raise HTTPException(
                status_code=502,
                detail="Ollama가 빈 답변을 반환했습니다.",
            )

        # React에 JSON 응답 반환
        return ChatResponse(
            answer=answer,
            model="qwen3.5:4b",
        )

    # Ollama가 HTTP 4xx / 5xx 오류를 반환한 경우
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama 응답 오류: {error.response.status_code}",
        )

    # Ollama 연결 실패 또는 시간 초과
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Ollama 연결 실패 또는 응답 시간 초과",
        )

    # 응답이 올바른 JSON 형식이 아닐 경우
    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="Ollama 응답을 해석할 수 없습니다.",
        )


# PDF 업로드 API
@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):

    # 업로드 파일명 확인
    filename = Path(file.filename or "").name

    # PDF 확장자 검사
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(400, "PDF 파일만 업로드할 수 있습니다.")

    # PDF 파일 고유 ID 생성
    document_id = uuid4().hex

    # 서버 저장 파일명 생성
    save_path = UPLOAD_DIR / f"{document_id}.pdf"

    # 업로드 파일 크기
    file_size = 0

    try:
        # PDF 파일 서명 확인
        header = await file.read(5)

        if header != b"%PDF-":
            raise HTTPException(400, "올바른 PDF 파일이 아닙니다.")

        # 파일 저장
        with save_path.open("wb") as output:
            output.write(header)
            file_size += len(header)

            # 파일을 1MB씩 나누어 읽기
            while chunk := await file.read(1024 * 1024):
                file_size += len(chunk)

                # 20MB 초과 시 업로드 중단
                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(413, "파일 크기는 20MB 이하여야 합니다.")

                output.write(chunk)

    except Exception:
        # 실패한 파일은 삭제
        save_path.unlink(missing_ok=True)
        raise

    finally:
        # 업로드 파일 닫기
        await file.close()

    # 업로드 결과 반환
    return {
        "document_id": document_id,
        "filename": filename,
        "size": file_size,
        "status": "uploaded",
    }


# PDF 페이지별 텍스트 추출 API
@app.get("/api/documents/{document_id}/pages")
def get_document_pages(document_id: str):

    # 문서 ID 형식 검사
    if len(document_id) != 32 or any(c not in "0123456789abcdef" for c in document_id):
        raise HTTPException(400, "올바르지 않은 문서 ID입니다.")

    # 업로드된 PDF의 저장 경로
    pdf_path = UPLOAD_DIR / f"{document_id}.pdf"

    # 파일 존재 여부 확인
    if not pdf_path.is_file():
        raise HTTPException(404, "PDF 파일을 찾을 수 없습니다.")

    try:
        # PDF 파일 열기 (암호가 걸린 PDF는 여기서 예외 발생)
        with pdfplumber.open(pdf_path) as pdf:

            # 페이지별 텍스트 목록
            pages = []

            # 모든 페이지 순회
            for page_index, page in enumerate(pdf.pages):

                # 본문 + 표(Markdown)를 위→아래 순서로
                parsed = page_to_markdown(page)
                text = parsed["markdown"]

                # 페이지 번호와 텍스트 저장
                pages.append({
                    "page": page_index + 1,
                    "text": text,
                    "characters": len(text),
                    "section": parsed["side_label"],   # 오른쪽 목차 라벨 (청크 메타데이터용)
                    "tables": parsed["tables"],
                })

            # 추출 결과 반환
            return {
                "document_id": document_id,
                "total_pages": len(pdf.pages),
                "pages": pages,
            }

    # FastAPI에서 발생시킨 오류는 그대로 전달
    except HTTPException:
        raise

    # PDF 읽기 실패 (손상 / 암호화 등)
    except Exception:
        raise HTTPException(422, "PDF 파일을 읽을 수 없습니다. (손상되었거나 암호가 설정된 파일)")


# PDF 텍스트 추출 품질 비교 API
@app.get("/api/documents/{document_id}/inspect")
def inspect_document(document_id: str, page_number: int = 1):

    # 문서 ID 검사
    if len(document_id) != 32 or any(c not in "0123456789abcdef" for c in document_id):
        raise HTTPException(400, "올바르지 않은 문서 ID입니다.")

    # PDF 경로 생성
    pdf_path = UPLOAD_DIR / f"{document_id}.pdf"

    # PDF 존재 여부 확인
    if not pdf_path.is_file():
        raise HTTPException(404, "PDF 파일을 찾을 수 없습니다.")

    try:
        # PDF 열기
        with pymupdf.open(pdf_path) as pdf:

            # 암호화된 문서 검사
            if pdf.needs_pass:
                raise HTTPException(400, "암호화된 PDF는 지원하지 않습니다.")

            # 페이지 번호 검사
            if page_number < 1 or page_number > len(pdf):
                raise HTTPException(400, "페이지 번호가 범위를 벗어났습니다.")

            # 요청한 페이지 가져오기
            page = pdf[page_number - 1]

            # 기존 텍스트 추출
            original_text = page.get_text("text", sort=True)

            # 페이지의 본문 후보 영역 설정
            body_rect = pymupdf.Rect(
                0,
                0,
                page.rect.width * 0.85,
                page.rect.height
            )

            # 본문 후보 영역만 텍스트 추출
            body_text = page.get_text(
                "text",
                clip=body_rect,
                sort=True
            )

            # 텍스트 블록과 위치 추출
            blocks = []

            for block in page.get_text("blocks", sort=True):

                # 이미지 블록은 제외
                if block[6] != 0:
                    continue

                # 좌표와 텍스트 저장
                blocks.append({
                    "x0": round(block[0], 1),
                    "y0": round(block[1], 1),
                    "x1": round(block[2], 1),
                    "y1": round(block[3], 1),
                    "text": block[4].strip(),
                })

            # PDF 표 자동 감지
            tables = []

            for table in page.find_tables().tables:

                # 감지된 표를 Markdown으로 변환
                tables.append({
                    "rows": table.row_count,
                    "columns": table.col_count,
                    "markdown": table.to_markdown(),
                })

            # 비교 결과 반환
            return {
                "document_id": document_id,
                "page": page_number,
                "page_width": round(page.rect.width, 1),
                "original_text": original_text,
                "body_text": body_text,
                "blocks": blocks,
                "tables": tables,
            }

    except HTTPException:
        raise

    # PDF 처리 실패
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, ValueError):
        raise HTTPException(422, "PDF 분석에 실패했습니다.")


# PDF 텍스트 블록으로 본문 영역 자동 추정
def detect_body_region(page):

    # 이미지와 빈 블록 제외
    blocks = [
        block
        for block in page.get_text("blocks")
        if block[6] == 0 and block[4].strip()
    ]

    # 텍스트가 없는 페이지 처리
    if not blocks:
        return None, [], []

    # 가로 폭이 가장 넓은 블록 선택
    reference = max(
        blocks,
        key=lambda block: block[2] - block[0]
    )

    # 기준 블록의 가로 좌표
    ref_left = reference[0]
    ref_right = reference[2]

    # 본문과 제외 영역 분류
    body_blocks = []
    excluded_blocks = []

    for block in blocks:

        # 기준 블록과 가로 영역이 겹치는지 확인
        overlaps = (
            block[0] < ref_right
            and block[2] > ref_left
        )

        if overlaps:
            body_blocks.append(block)
        else:
            excluded_blocks.append(block)

    # 본문 블록의 왼쪽 끝 계산
    left = min(block[0] for block in body_blocks)

    # 본문 블록의 오른쪽 끝 계산
    right = max(block[2] for block in body_blocks)

    # 본문 영역 생성
    body_rect = pymupdf.Rect(
        left,
        page.rect.y0,
        right,
        page.rect.y1
    )

    return body_rect, body_blocks, excluded_blocks


# PDF 자동 본문 감지 테스트 API
@app.get("/api/documents/{document_id}/auto-extract")
def auto_extract_document(document_id: str, page_number: int = 1):

    # 문서 ID 형식 검사
    if len(document_id) != 32 or any(c not in "0123456789abcdef" for c in document_id):
        raise HTTPException(400, "올바르지 않은 문서 ID입니다.")

    # PDF 저장 경로
    pdf_path = UPLOAD_DIR / f"{document_id}.pdf"

    # 파일 존재 여부 검사
    if not pdf_path.is_file():
        raise HTTPException(404, "PDF 파일을 찾을 수 없습니다.")

    try:
        # PDF 열기
        with pymupdf.open(pdf_path) as pdf:

            # 암호화된 PDF 확인
            if pdf.needs_pass:
                raise HTTPException(400, "암호화된 PDF는 지원하지 않습니다.")

            # 페이지 범위 검사
            if not 1 <= page_number <= len(pdf):
                raise HTTPException(400, "잘못된 페이지 번호입니다.")

            # 요청한 페이지 선택
            page = pdf[page_number - 1]

            # 원본 텍스트 추출
            original_text = page.get_text("text", sort=True)

            # 본문 영역 자동 감지
            body_rect, body_blocks, excluded = detect_body_region(page)

            # 감지된 영역에서 텍스트 추출
            body_text = (
                page.get_text("text", clip=body_rect, sort=True)
                if body_rect is not None
                else ""
            )

            # 제외된 텍스트와 좌표 저장
            excluded_items = [
                {
                    "x0": round(block[0], 1),
                    "x1": round(block[2], 1),
                    "text": block[4].strip(),
                }
                for block in excluded
            ]

            # 분석 결과 반환
            return {
                "document_id": document_id,
                "page": page_number,
                "body_region": {
                    "x0": round(body_rect.x0, 1),
                    "x1": round(body_rect.x1, 1),
                } if body_rect else None,
                "original_text": original_text,
                "body_text": body_text,
                "body_block_count": len(body_blocks),
                "excluded_blocks": excluded_items,
                "review_required": bool(excluded_items),
            }

    except HTTPException:
        raise

    # PDF 처리 실패
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, ValueError):
        raise HTTPException(422, "PDF 분석에 실패했습니다.")
