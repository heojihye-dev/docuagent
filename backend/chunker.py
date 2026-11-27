"""
청킹: 파싱 결과(페이지별 블록)를 검색용 조각(chunk)으로 나눈다.

핵심 원칙: "어느 조각 하나만 검색되더라도, 그 조각만 보고 의미를 알 수 있게 자른다."

규칙
1. 섹션(본문 제목) 단위로 나눈다.   예) 3.4.2 측정값 / [1] 측정자료 전송 (TDAH) / (1) 자료전송인 경우
   - 오른쪽 목차 라벨은 본문과 어긋나는 페이지가 많아서 쓰지 않는다.
2. 표는 본문과 따로, 통째로 한 조각. 큰 표는 행 묶음으로 나누고 조각마다 헤더를 다시 붙인다.
3. 페이지를 넘어가는 표(이전 페이지 끝 표 + 다음 페이지 첫 표, 열 개수 같음)는 하나로 합친다.
4. 줄 끝에서 끊긴 문장을 이어 붙인다.  예) '관제서\\n버의' → '관제서버의'
5. 긴 섹션은 문단 경계에서 나눈다 (문장 중간에서 자르지 않음).
+ CRC 16진수 테이블(0x0000, 0x1021, ...)은 검색 잡음이라 한 줄 안내로 줄인다.

Java로 비유하면: 파서가 만든 List<Block>을 순회하며 상태(현재 섹션 경로, 문단 버퍼)를 들고
조각(List<Chunk>)을 만들어내는 상태 기계(state machine).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# 본문 최대 글자 수 (조각 크기: 중간)
MAX_TEXT_CHARS = 800
# 표 조각 최대 글자 수 (넘으면 행 묶음으로 나눔)
MAX_TABLE_CHARS = 1200

# ------------------------------------------------------------
# 1. 줄 분류용 정규식
# ------------------------------------------------------------

# 제목: (패턴, 레벨) — 레벨이 작을수록 상위
# 번호는 1~2자리만 허용하고, 번호 뒤에는 반드시 '.' 또는 공백이 와야 한다.
# → '30.40001P0101D' 같은 샘플 데이터 줄을 제목으로 오인하지 않음
HEADING_PATTERNS = [
    (re.compile(r"^\d{1,2}\.\d{1,2}\.\d{1,2}\.?\s+\S"), 3),   # 3.4.2 측정값
    (re.compile(r"^\d{1,2}\.\d{1,2}\.?\s+\S"), 2),            # 2.1. 전송자료의 제한 / 3.3 5초 측정자료
    (re.compile(r"^\d{1,2}\.\s+[가-힣A-Za-z]"), 1),           # 4. 메시지
    (re.compile(r"^\[\d+\]\s*\S"), 10),                       # [1] 측정자료 전송 (TDAH)
    (re.compile(r"^\(\d+\)\s*[가-힣A-Za-z]"), 11),            # (1) 자료전송인 경우
]
MAX_HEADING_LEN = 60
# 문장('…한다.')이나 그림 속 끊긴 글자('(1) NTP 접속 및')는 제목이 아니다
NOT_HEADING_END_RE = re.compile(r"(다\.|\s(및|시|와|과|의|을|를))$")

# 새 문단을 시작하는 줄 (목록 기호, 주석, 예시 등)
PARA_START_RE = re.compile(r"^(-|●|※|・|•|:|-->|\d+\)|\(\w+\s*\d*\)|\[|예\d*\)|\*|\d+\)\s)")

# 줄바꿈을 유지해야 하는 줄: 송수신 절차 화살표 그림, 코드
DIAGRAM_RE = re.compile(r"[↤↦]|-{4,}>")
CODE_RE = re.compile(r"[;{}]\s*$|^\s*(#define|/\*|\*/|static |void |int |for\s*\(|poly|c\s*=|crctable)")

# CRC 테이블 값만 있는 줄: 0x0000, 0x1021, ...
HEX_ROW_RE = re.compile(r"^(0x[0-9a-fA-F]{4},?\s*)+$")
HEX_PLACEHOLDER = "[CRC 테이블 값 256개 생략 — 다항식 0x1021로 생성]"


def heading_level(line: str) -> int | None:
    if len(line) > MAX_HEADING_LEN or NOT_HEADING_END_RE.search(line):
        return None
    for pattern, level in HEADING_PATTERNS:
        if pattern.match(line):
            return level
    return None


# ------------------------------------------------------------
# 2. 페이지 블록 → 하나의 흐름 (페이지 넘어가는 표 합치기)
# ------------------------------------------------------------

@dataclass
class Item:
    kind: str           # "text" | "table"
    text: str
    pages: list[int]
    columns: int = 0


def flatten(pages: list[dict]) -> list[Item]:
    items: list[Item] = []
    for p in pages:
        for bi, b in enumerate(p["blocks"]):
            if b["kind"] == "table":
                prev = items[-1] if items else None
                # 규칙 3: 이 페이지의 첫 블록이 표이고, 직전 페이지 마지막 블록도 열 개수가 같은 표 → 이어지는 표
                if (
                    bi == 0 and prev is not None and prev.kind == "table"
                    and prev.columns == b["columns"] and p["page"] - 1 in prev.pages
                ):
                    lines = b["markdown"].split("\n")
                    # 이어지는 쪽에서는 첫 행이 헤더로 잡혀 있으므로 구분선만 빼고 전부 데이터 행으로
                    rows = [l for i, l in enumerate(lines) if i != 1]
                    prev.text += "\n" + "\n".join(rows)
                    prev.pages.append(p["page"])
                    continue
                items.append(Item("table", b["markdown"], [p["page"]], b["columns"]))
            else:
                items.append(Item("text", b["markdown"], [p["page"]]))
    return items


# ------------------------------------------------------------
# 3. 흐름 → 조각
# ------------------------------------------------------------

@dataclass
class Paragraph:
    text: str
    pages: set[int] = field(default_factory=set)
    keep_lines: bool = False   # 그림/코드처럼 줄바꿈을 유지할 문단


def _section_path(stack: list[tuple[int, str]]) -> str:
    return " > ".join(title for _, title in stack) or "문서 개요"


def build_chunks(pages: list[dict], security_level: str = "confidential") -> list[dict]:
    chunks: list[dict] = []
    stack: list[tuple[int, str]] = []          # 현재 섹션 경로 [(레벨, 제목)]
    paras: list[Paragraph] = []                # 현재 섹션의 본문 문단
    last_para_before_table = ""

    def add_chunk(kind: str, body: str, page_set, section: str):
        text = f"[{section}]\n{body}".strip()
        chunks.append({
            "chunk_id": len(chunks),
            "type": kind,
            "section": section,
            "pages": sorted(page_set),
            "security_level": security_level,
            "characters": len(text),
            "text": text,
        })

    def flush_text():
        """현재 섹션 문단들을 MAX_TEXT_CHARS 이하 조각으로 (문단 경계에서) 나눈다."""
        nonlocal paras
        section = _section_path(stack)
        buf: list[Paragraph] = []
        size = 0
        for para in paras:
            for piece in _split_long(para):
                if buf and size + len(piece.text) > MAX_TEXT_CHARS:
                    _emit_text(buf, section)
                    buf, size = [], 0
                buf.append(piece)
                size += len(piece.text) + 1
        if buf:
            _emit_text(buf, section)
        paras = []

    def _emit_text(buf: list[Paragraph], section: str):
        body = "\n".join(p.text for p in buf)
        if not body.strip():
            return
        code_lines = sum(1 for p in buf if p.keep_lines and CODE_RE.search(p.text))
        kind = "code" if code_lines > len(buf) / 2 else "text"
        add_chunk(kind, body, set().union(*(p.pages for p in buf)), section)

    for item in flatten(pages):
        # ---- 표 ----
        if item.kind == "table":
            section = _section_path(stack)
            caption = last_para_before_table if len(last_para_before_table) <= 80 else ""
            for part in _split_table(item.text):
                body = (caption + "\n" if caption else "") + part
                add_chunk("table", body, item.pages, section)
            continue

        # ---- 본문 한 줄 ----
        line = item.text.strip()
        page = item.pages[0]
        if not line:
            continue

        # 규칙 1: 제목이면 지금까지 모은 본문을 내보내고 섹션 경로 갱신
        level = heading_level(line)
        if level is not None:
            flush_text()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, line))
            last_para_before_table = ""
            continue

        # CRC 16진수 테이블 줄 → 한 줄 안내로 축약 (연속된 줄은 안내 1번만)
        if HEX_ROW_RE.match(line):
            if not (paras and paras[-1].text == HEX_PLACEHOLDER):
                paras.append(Paragraph(HEX_PLACEHOLDER, {page}, keep_lines=True))
            continue

        keep = bool(DIAGRAM_RE.search(line) or CODE_RE.search(line))
        prev = paras[-1] if paras else None
        # 규칙 4: 새 문단 기호로 시작하지 않는 일반 줄은 앞 문단에 이어 붙인다 (줄 끝 끊김 복원)
        if prev and not keep and not prev.keep_lines and not PARA_START_RE.match(line):
            prev.text += line
            prev.pages.add(page)
        else:
            paras.append(Paragraph(line, {page}, keep_lines=keep))
        last_para_before_table = paras[-1].text

    flush_text()
    return chunks


# ------------------------------------------------------------
# 4. 나누기 도우미
# ------------------------------------------------------------

def _split_long(para: Paragraph) -> list[Paragraph]:
    """한 문단이 MAX_TEXT_CHARS보다 길면 문장 끝('다.', '. ')에서 나눈다."""
    if len(para.text) <= MAX_TEXT_CHARS:
        return [para]
    sentences = re.split(r"(?<=다\.)\s*|(?<=\.)\s+", para.text)
    out, cur = [], ""
    for s in sentences:
        if cur and len(cur) + len(s) > MAX_TEXT_CHARS:
            out.append(Paragraph(cur, set(para.pages), para.keep_lines))
            cur = ""
        cur += s
    if cur:
        out.append(Paragraph(cur, set(para.pages), para.keep_lines))
    return out


def _split_table(md: str) -> list[str]:
    """규칙 2: 표는 통째로. 너무 크면 행 묶음으로 나누고 조각마다 헤더(2줄)를 다시 붙인다."""
    if len(md) <= MAX_TABLE_CHARS:
        return [md]
    lines = md.split("\n")
    header, rows = lines[:2], lines[2:]
    header_len = sum(len(h) + 1 for h in header)
    parts, cur, size = [], [], header_len
    for r in rows:
        if cur and size + len(r) + 1 > MAX_TABLE_CHARS:
            parts.append("\n".join(header + cur))
            cur, size = [], header_len
        cur.append(r)
        size += len(r) + 1
    if cur:
        parts.append("\n".join(header + cur))
    return parts
