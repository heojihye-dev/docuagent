"""
좌표 기반 PDF 파서 (pdfplumber 버전)

왜 pdfplumber인가
- HWP → "Microsoft Print to PDF"로 만든 PDF는 한글과 기호/숫자를 서로 다른 순서로 그린다.
  PyMuPDF는 그 "그리는 순서"로 글자를 이어붙여 '전류 2번' → '전류 번 2'처럼 깨지지만,
  pdfplumber는 처음부터 글자를 좌표(y → x)로 정렬해서 조립하므로 이 문제가 없다.
- 표 감지도 이 문서에서 더 많이 잡는다 (특히 '헤더/바디(단위:Byte)' 전문형식 표).
- 라이선스: pdfplumber/pdfminer.six는 MIT (PyMuPDF는 AGPL 또는 상용).

이 모듈이 추가로 하는 일 (pdfplumber 기본 기능에 없는 것)
- 본문 테두리 밖 사이드 라벨(목차) 분리 → 청크 메타데이터용
- 병합 셀(None)을 실제 덮고 있는 칸 값으로 채움 → 행 단위로 잘라도 의미 유지
- 다단 헤더 평탄화: 'TDUH' + '30분' → 'TDUH 30분'
- 본문과 표를 위→아래 순서로 섞어 페이지 Markdown 생성

Java로 비유하면: 각 글자를 (x, y) 좌표를 가진 객체로 보고
Comparator(y, x)로 정렬해서 다시 조립하는 방식.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pdfplumber
from pdfplumber.page import Page


@dataclass
class Char:
    c: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def h(self) -> float:
        return self.y1 - self.y0


# 표 감지 설정: 선(테두리)이 그려진 표 기준
TABLE_SETTINGS = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
}

# "- 6 -" 형태의 쪽번호
PAGE_NUMBER_RE = re.compile(r"^-\s*\d+\s*-$")


# ------------------------------------------------------------
# 1. 글자 수집
# ------------------------------------------------------------

def collect_chars(page: Page) -> list[Char]:
    """페이지(또는 잘라낸 영역)의 글자를 좌표와 함께 꺼낸다. 공백은 간격으로 재계산."""
    return [
        Char(ch["text"], ch["x0"], ch["top"], ch["x1"], ch["bottom"])
        for ch in page.chars
        if not ch["text"].isspace()
    ]


# ------------------------------------------------------------
# 2. 글자 → 줄 → 문자열
# ------------------------------------------------------------

def group_lines(chars: list[Char]) -> list[list[Char]]:
    """y 중심이 비슷한 글자끼리 한 줄로 묶고, 줄 안에서는 x순 정렬."""
    if not chars:
        return []
    chars = sorted(chars, key=lambda ch: (ch.cy, ch.x0))
    lines: list[list[Char]] = [[chars[0]]]
    line_cy = chars[0].cy
    for ch in chars[1:]:
        if abs(ch.cy - line_cy) <= max(ch.h, 1) * 0.5:
            lines[-1].append(ch)
        else:
            lines.append([ch])
            line_cy = ch.cy
    return [sorted(line, key=lambda ch: ch.x0) for line in lines]


def line_to_text(line: list[Char]) -> str:
    """x 간격이 글자 높이의 20%보다 넓으면 띄어쓰기로 판단."""
    out = [line[0].c]
    for prev, cur in zip(line, line[1:]):
        if cur.x0 - prev.x1 > prev.h * 0.2:
            out.append(" ")
        out.append(cur.c)
    return "".join(out)


def chars_to_text(chars: list[Char], sep: str = "\n") -> str:
    return sep.join(line_to_text(l) for l in group_lines(chars))


def _in_rect(ch: Char, r) -> bool:
    return r[0] <= ch.cx <= r[2] and r[1] <= ch.cy <= r[3]


# ------------------------------------------------------------
# 3. 표 → 2차원 배열 → Markdown
# ------------------------------------------------------------

def table_to_grid(table, chars: list[Char]):
    """
    반환: (grid, header_row_count, from_above)
    - 칸 글자는 좌표 정렬로 조립
    - 병합된 칸(None)은 그 위치를 실제로 덮고 있는 원본 칸 값으로 채움
    """
    rows = table.rows
    nrow = len(rows)
    if nrow == 0:
        return [], 0, []
    ncol = max(len(r.cells) for r in rows)

    # 표 영역 글자만 미리 추림 (칸마다 전체 글자를 훑지 않도록)
    chars = [ch for ch in chars if _in_rect(ch, table.bbox)]

    # 각 열의 x 중심: 열 시작 x ~ 다음 열 시작 x(마지막 열은 표 오른쪽 끝)
    def col_start(c: int) -> float | None:
        xs = [r.cells[c][0] for r in rows if c < len(r.cells) and r.cells[c]]
        return min(xs) if xs else None

    starts = [col_start(c) for c in range(ncol)] + [table.bbox[2]]
    col_cx: list[float | None] = []
    for c in range(ncol):
        nxt = next((s for s in starts[c + 1:] if s is not None), None)
        col_cx.append((starts[c] + nxt) / 2 if starts[c] is not None and nxt is not None else None)

    origins = []
    grid: list[list[str | None]] = [[None] * ncol for _ in range(nrow)]
    for ri, r in enumerate(rows):
        for ci, cell in enumerate(r.cells):
            if cell is None:
                continue
            inside = [ch for ch in chars if _in_rect(ch, cell)]
            text = chars_to_text(inside, sep=" ").replace("|", "\\|")
            grid[ri][ci] = text
            origins.append((ri, cell, text))

    # 병합 칸 채우기 + 값이 어느 행에서 왔는지 기록
    source_row = [[ri] * ncol for ri in range(nrow)]
    merged = [[grid[ri][ci] is None for ci in range(ncol)] for ri in range(nrow)]
    for ri, r in enumerate(rows):
        # 행 중심은 2단 헤더 경계와 겹칠 수 있어서 행 윗부분 지점을 사용
        cy = r.bbox[1] + min(3.0, (r.bbox[3] - r.bbox[1]) / 4)
        for ci in range(ncol):
            if grid[ri][ci] is not None:
                continue
            cx = col_cx[ci]
            grid[ri][ci] = ""
            if cx is None:
                continue
            for (oi, rect, text) in origins:
                if rect[0] <= cx <= rect[2] and rect[1] <= cy <= rect[3]:
                    source_row[ri][ci] = oi
                    grid[ri][ci] = text
                    break

    # ---- 헤더 행 수 판정 ----
    # 1행은 항상 헤더. 다음 행(ri)은 아래 조건을 모두 만족할 때만 '하위 헤더'로 본다.
    #  1) 직전 헤더 행에 가로 병합 칸(그룹 제목, 예: 'TDUH', '항목1')이 있다
    #  2) 그룹 제목 밑이 아닌 열은 위에서 세로로 내려와 덮여 있거나(예: '일자'),
    #     덮여 있지 않다면 데이터처럼 보이지 않는 글자여야 한다 (예: '자료구분'은 OK, 'O'/'4'는 데이터)
    # → '자료구분'(가로 병합) 아래 'TDDH | FIV | O | X' 같은 데이터 행을 헤더로 오인하지 않게.
    def covered_from_above(ri: int, ci: int) -> bool:
        return merged[ri][ci] and source_row[ri][ci] < ri

    def in_hspan(ri: int, ci: int) -> bool:
        # 같은 행에서 옆 칸과 같은 원본 칸을 공유하면 가로 병합의 일부
        same = lambda a, b: source_row[ri][a] == source_row[ri][b] == ri and (merged[ri][a] or merged[ri][b])
        return (ci > 0 and same(ci - 1, ci)) or (ci + 1 < ncol and same(ci, ci + 1))

    header_rows = 1
    for ri in range(1, nrow):
        prev = ri - 1
        if covered_from_above(ri, 0) and all(covered_from_above(ri, c) or in_hspan(prev, c) for c in range(ncol)):
            ok = True  # 전형적인 2단 헤더 (예: '일자'가 2행 걸침 + 'TDUH' 아래 '30분/5분')
        elif any(in_hspan(prev, c) for c in range(ncol)):
            ok = all(
                covered_from_above(ri, c) or in_hspan(prev, c) or not _looks_like_data(grid[ri][c] or "")
                for c in range(ncol)
            )
        else:
            ok = False
        if not ok:
            break
        header_rows = ri + 1
    if header_rows >= nrow:
        header_rows = 1

    # 헤더 평탄화용: 위에서 세로로 내려온 칸인지 표시
    from_above = [[covered_from_above(r, c) for c in range(ncol)] for r in range(nrow)]
    return [[c or "" for c in row] for row in grid], header_rows, from_above


_DATA_RE = re.compile(r"^[OX○×ㅇ\-\d.,~\s()]*$")


def _looks_like_data(text: str) -> bool:
    """'O', 'X', '4', '25.72', '-' 처럼 값으로 보이는 칸."""
    return bool(_DATA_RE.match(text.strip()))


def grid_to_markdown(grid: list[list[str]], hdr: int, from_above: list[list[bool]]) -> str:
    ncol = len(grid[0])

    # 다단 헤더 평탄화: 'TDUH' + '30분' → 'TDUH 30분'
    # 세로 병합으로 내려온 칸('일자' 2행)만 건너뛴다. 글자가 같다고 지우지 않음 (값 손실 방지)
    header = []
    for c in range(ncol):
        parts = [grid[r][c] for r in range(hdr) if grid[r][c] and not from_above[r][c]]
        header.append(" ".join(parts))

    # 완전히 빈 행 제거 (양식의 빈 입력 칸 등)
    body = [r for r in grid[hdr:] if any(v.strip() for v in r)]

    md = ["| " + " | ".join(header) + " |", "|" + "---|" * ncol]
    md += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(md)


# ------------------------------------------------------------
# 4. 본문 영역 감지 (페이지 테두리 세로선 기준)
# ------------------------------------------------------------

def detect_frame(page: Page) -> tuple[float, float, float, float] | None:
    """
    페이지 높이의 절반 이상인 세로선을 찾아 가장 왼쪽 ~ 가장 오른쪽 선을 본문으로 본다.
    맨 오른쪽 두 선 사이가 좁으면(페이지 폭 12% 미만) 사이드바로 보고 제외.
    (이 문서: 45~547 본문 / 547~593 오른쪽 목차 라벨)
    """
    W, H = float(page.width), float(page.height)
    xs = sorted({
        round(e["x0"], 1)
        for e in page.edges
        if e["orientation"] == "v" and (e["bottom"] - e["top"]) > H * 0.5
    })
    if len(xs) < 2:
        return None
    left, right = xs[0], xs[-1]
    if len(xs) >= 3 and xs[-1] - xs[-2] < W * 0.12:
        right = xs[-2]
    if right - left < W * 0.5:
        return None

    # ---- 검증: 큰 표의 테두리를 페이지 테두리로 착각하지 않기 ----
    # 진짜 페이지 테두리는 페이지 왼쪽 끝 근처에 있고, 그 왼쪽 바깥에는 본문 글자가 없다.
    # (이 문서: 왼쪽 선 x≈45 = 폭의 8%, 왼쪽 바깥 글자 0개)
    # 큰 표는 페이지 안쪽에서 시작하고, 표 왼쪽에 본문이 있을 수 있다.
    # → 이 경우 테두리로 인정하지 않고 페이지 전체를 본문으로 쓴다. (글자 유실 방지)
    if left > W * 0.15:
        return None
    left_outside = sum(
        1 for ch in page.chars
        if not ch["text"].isspace() and (ch["x0"] + ch["x1"]) / 2 < left
    )
    if left_outside > 3:  # 선 위에 걸친 기호 등 몇 글자는 허용
        return None

    # 선 두께만큼 살짝 안쪽 / 페이지 경계를 넘지 않게
    x0, x1 = max(left, 0), min(right, W)
    return (x0, 0, x1, H)


# ------------------------------------------------------------
# 5. 페이지 → Markdown (본문 + 표를 위에서 아래 순서로)
# ------------------------------------------------------------

def page_to_markdown(page: Page, drop_page_number: bool = True) -> dict:
    """
    반환:
    {
      "markdown":   페이지 전체(본문 + 표) Markdown,
      "side_label": 본문 밖 라벨(예: '3.2.측정항목코드') → 청크 메타데이터용,
      "tables":     [{"rows", "columns", "bbox", "markdown"}, ...]
    }
    """
    frame = detect_frame(page)
    body = page.crop(frame, strict=False) if frame else page
    chars = collect_chars(body)

    side_label = ""
    if frame:
        side = [ch for ch in collect_chars(page) if ch.x0 >= frame[2]]
        # 사이드바는 폭이 좁아 단어가 줄바꿈되므로 공백 없이 붙인다
        side_label = chars_to_text(side, sep="")

    table_items = []
    table_rects = []
    for t in body.find_tables(TABLE_SETTINGS):
        grid, hdr, from_above = table_to_grid(t, chars)
        if not grid:
            continue
        # 1x1 '표'는 글상자(예: '응답' 박스)라서 본문 텍스트로 처리
        if len(grid) == 1 and len(grid[0]) == 1:
            continue
        table_rects.append(t.bbox)
        table_items.append({
            "y": t.bbox[1],
            "kind": "table",
            "rows": len(grid),
            "columns": len(grid[0]),
            "bbox": [round(v, 1) for v in t.bbox],
            "markdown": grid_to_markdown(grid, hdr, from_above),
        })

    text_chars = [ch for ch in chars if not any(_in_rect(ch, r) for r in table_rects)]

    text_items = []
    for line in group_lines(text_chars):
        text = line_to_text(line)
        if drop_page_number and PAGE_NUMBER_RE.match(text.strip()):
            continue
        text_items.append({"y": min(ch.y0 for ch in line), "kind": "text", "markdown": text})

    items = sorted(text_items + table_items, key=lambda it: it["y"])
    parts = [("\n" + it["markdown"] + "\n") if it["kind"] == "table" else it["markdown"] for it in items]

    return {
        "markdown": "\n".join(parts).strip(),
        "side_label": side_label,
        "tables": [{k: v for k, v in t.items() if k not in ("y", "kind")} for t in table_items],
        # 청킹용: 본문 줄과 표를 위→아래 순서 그대로 (표는 열 개수 포함)
        "blocks": [
            {"kind": it["kind"], "markdown": it["markdown"], **({"columns": it["columns"]} if it["kind"] == "table" else {})}
            for it in items
        ],
    }


def parse_pdf(path) -> list[dict]:
    """PDF 전체를 페이지별로 파싱."""
    with pdfplumber.open(path) as pdf:
        return [
            {"page": i + 1, **page_to_markdown(page)}
            for i, page in enumerate(pdf.pages)
        ]
