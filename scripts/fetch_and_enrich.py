#!/usr/bin/env python3
"""
《명상록(Meditations by Marcus Aurelius)》 퍼블릭 도메인 수집 및
로컬 Ollama(Gemma 4) 기반 4중 학습 데이터(한국어/한자자형/영어어원/시스템설계비유) 생성기.

표준 라이브러리만 사용하므로 별도 pip 설치 없이 실행할 수 있습니다.

사용 예시:
  1) 원문 수집만 실행:
     python scripts/fetch_and_enrich.py --fetch-only

  2) 테스트로 5절만 AI 가공:
     python scripts/fetch_and_enrich.py --limit 5

  3) 전체 실행 (중단 후 재실행 시 자동 이어하기):
     python scripts/fetch_and_enrich.py

  4) 다른 Ollama 모델 사용:
     set OLLAMA_MODEL=gemma4:e4b
     python scripts/fetch_and_enrich.py
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

try:
    import certifi  # type: ignore
except ImportError:
    certifi = None

# 프로젝트 경로 설정
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
RAW_JSON_PATH = DATA_DIR / "meditations_raw.json"
CSV_OUTPUT_PATH = OUTPUT_DIR / "meditations_sheets.csv"

# Project Gutenberg #2680 (Marcus Aurelius - Meditations, translated by George Long)
GUTENBERG_URLS = [
    "https://www.gutenberg.org/cache/epub/2680/pg2680.txt",
    "https://www.gutenberg.org/files/2680/2680-0.txt",
]

# 고정 CSV 컬럼 스키마
CSV_COLUMNS = [
    "id",
    "en_text",
    "ko_trans",
    "hanja_breakdown",
    "eng_etymology",
    "system_analogy",
    "completed",
    "study_date",
    "my_note",
]

# 네트워크 실패 시 기본 생성되는 샘플 5절
FALLBACK_SAMPLES = [
    {
        "id": "Book 2-1",
        "book": 2,
        "section": 1,
        "en_text": (
            "Begin the morning by saying to thyself, I shall meet with the busy-body, "
            "the ungrateful, arrogant, deceitful, envious, unsocial. All these things happen "
            "to them by reason of their ignorance of what is good and evil. But I who have seen "
            "the nature of the good that it is beautiful, and of the bad that it is ugly, and "
            "the nature of him who does wrong, that it is akin to me, can neither be injured by "
            "any of them, nor can I be angry with my kinsman, nor hate him."
        ),
    },
    {
        "id": "Book 4-3",
        "book": 4,
        "section": 3,
        "en_text": (
            "Men seek retreats for themselves, houses in the country, sea-shores, and mountains; "
            "and thou too art wont to desire such things very much. But this is altogether a mark "
            "of the most common sort of men, for it is in thy power whenever thou shalt choose to "
            "retire into thyself. For nowhere either with more quiet or more freedom from trouble "
            "does a man retire than into his own soul."
        ),
    },
    {
        "id": "Book 5-1",
        "book": 5,
        "section": 1,
        "en_text": (
            "In the morning when thou risest unwillingly, let this thought be present—I am rising "
            "to the work of a human being. Why then am I dissatisfied if I am going to do the things "
            "for which I exist and for which I was brought into the world? Or have I been made for "
            "this, to lie in the bed-clothes and keep myself warm?"
        ),
    },
    {
        "id": "Book 7-59",
        "book": 7,
        "section": 59,
        "en_text": (
            "Look within. Within is the fountain of good, and it will ever bubble up, "
            "if thou wilt ever dig."
        ),
    },
    {
        "id": "Book 8-47",
        "book": 8,
        "section": 47,
        "en_text": (
            "If thou art pained by any external thing, it is not this thing that disturbs thee, "
            "but thy own judgment about it. And it is in thy power to wipe out this judgment now."
        ),
    },
]

BOOK_ORDINALS = {
    "FIRST": 1,
    "SECOND": 2,
    "THIRD": 3,
    "FOURTH": 4,
    "FIFTH": 5,
    "SIXTH": 6,
    "SEVENTH": 7,
    "EIGHTH": 8,
    "NINTH": 9,
    "TENTH": 10,
    "ELEVENTH": 11,
    "TWELFTH": 12,
}

ROMAN_RE = re.compile(r"^([IVXLCDM]+)\.\s+(.*)$")
ARABIC_RE = re.compile(r"^(\d+)\.\s+(.*)$")


def roman_to_int(s: str) -> int:
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    prev = 0
    for ch in reversed(s.upper()):
        val = values.get(ch, 0)
        if val < prev:
            total -= val
        else:
            total += val
        prev = val
    return total


def download_gutenberg_text(timeout: int = 20) -> str | None:
    headers = {"User-Agent": "MeditationsStudyBuilder/1.0 (Public Domain Educational Tool)"}
    ssl_ctx = (
        ssl.create_default_context(cafile=certifi.where())
        if certifi is not None
        else ssl.create_default_context()
    )
    for url in GUTENBERG_URLS:
        try:
            print(f"[다운로드] {url} 시도 중...")
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout, context=ssl_ctx) as resp:
                raw = resp.read().decode("utf-8-sig", errors="replace")
                if "THE FIRST BOOK" in raw and "THE TWELFTH BOOK" in raw:
                    print(f"[다운로드 성공] {len(raw):,} 문자 수신")
                    return raw
        except Exception as exc:
            print(f"[경고] {url} 다운로드 실패: {exc}")
            if "CERTIFICATE_VERIFY_FAILED" in str(exc):
                print(
                    "       [힌트] Windows Python SSL 인증서 오류인 경우 `pip install certifi`를 설치하거나,\n"
                    "              브라우저에서 https://www.gutenberg.org/cache/epub/2680/pg2680.txt 를 받은 뒤\n"
                    "              `--local-txt 경로` 옵션으로 파싱할 수 있습니다."
                )
    return None


def parse_gutenberg_meditations(text: str) -> list[dict[str, Any]]:
    """Project Gutenberg #2680 원문을 Book/Section 단위로 파싱합니다."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 본문 시작/끝 범위 추출
    start_marker = "THE FIRST BOOK"
    end_marker = "APPENDIX"
    gutenberg_end = "*** END OF THE PROJECT GUTENBERG EBOOK"

    # 목차(CONTENTS) 이후 실제 본문 시작 위치 찾기 (마지막 또는 두 번째 등장)
    matches = [m.start() for m in re.finditer(r"(?m)^THE FIRST BOOK\s*$", text)]
    if not matches:
        return []
    start_idx = matches[-1]

    end_idx = len(text)
    for marker in (end_marker, gutenberg_end):
        pos = text.find(marker, start_idx)
        if pos != -1 and pos < end_idx:
            end_idx = pos

    body = text[start_idx:end_idx]

    # Book 헤더로 분할
    book_header_re = re.compile(
        r"(?m)^THE\s+(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|ELEVENTH|TWELFTH)\s+BOOK\s*$"
    )
    book_matches = list(book_header_re.finditer(body))
    if not book_matches:
        return []

    records: list[dict[str, Any]] = []

    for idx, match in enumerate(book_matches):
        book_num = BOOK_ORDINALS[match.group(1)]
        chunk_start = match.end()
        chunk_end = book_matches[idx + 1].start() if idx + 1 < len(book_matches) else len(body)
        chunk = body[chunk_start:chunk_end].strip()

        # 빈 줄 기준으로 문단 분리
        paragraphs = [
            re.sub(r"\s+", " ", p.strip())
            for p in re.split(r"\n\s*\n", chunk)
            if p.strip()
        ]

        sections: list[tuple[int, str]] = []
        current_sec_num: int | None = None
        current_parts: list[str] = []

        for para in paragraphs:
            # 책 말미의 주석/장소 표시(예: "Written among the Quadi...") 제외
            if para.startswith("[") and para.endswith("]"):
                continue

            m_roman = ROMAN_RE.match(para)
            m_arabic = ARABIC_RE.match(para)

            if m_roman:
                if current_sec_num is not None and current_parts:
                    sections.append((current_sec_num, " ".join(current_parts).strip()))
                current_sec_num = roman_to_int(m_roman.group(1))
                current_parts = [m_roman.group(2).strip()]
            elif m_arabic:
                if current_sec_num is not None and current_parts:
                    sections.append((current_sec_num, " ".join(current_parts).strip()))
                current_sec_num = int(m_arabic.group(1))
                current_parts = [m_arabic.group(2).strip()]
            else:
                if current_sec_num is not None:
                    current_parts.append(para)
                else:
                    # 번호 없이 문단 자체가 절인 경우 (일부 판본 대응)
                    next_num = len(sections) + 1
                    sections.append((next_num, para))

        if current_sec_num is not None and current_parts:
            sections.append((current_sec_num, " ".join(current_parts).strip()))

        for sec_num, en_text in sections:
            # 지나치게 짧은 각주/헤더성 텍스트 제외
            if len(en_text) < 15:
                continue
            records.append(
                {
                    "id": f"Book {book_num}-{sec_num}",
                    "book": book_num,
                    "section": sec_num,
                    "en_text": en_text,
                }
            )

    return records


def ensure_raw_data(
    force_download: bool = False,
    use_sample: bool = False,
    local_txt: str | None = None,
) -> list[dict[str, Any]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if local_txt:
        txt_path = Path(local_txt)
        raw_text = txt_path.read_text(encoding="utf-8-sig", errors="replace")
        records = parse_gutenberg_meditations(raw_text)
        print(f"[로컬 텍스트 파싱 완료] {txt_path} -> 총 {len(records)}절 추출")
        if records:
            with RAW_JSON_PATH.open("w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            print(f"[저장 완료] {RAW_JSON_PATH} ({len(records)}절)")
            return records

    if RAW_JSON_PATH.exists() and not force_download and not use_sample:
        with RAW_JSON_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if data:
            print(f"[로컬 캐시 사용] {RAW_JSON_PATH} ({len(data)}절)")
            return data

    records: list[dict[str, Any]] = []
    if not use_sample:
        raw_text = download_gutenberg_text()
        if raw_text:
            records = parse_gutenberg_meditations(raw_text)
            print(f"[파싱 완료] 총 {len(records)}절 추출")

    if not records:
        print("[폴백 모드] 네트워크 실패 또는 샘플 요청으로 기본 5절을 생성합니다.")
        records = FALLBACK_SAMPLES

    with RAW_JSON_PATH.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"[저장 완료] {RAW_JSON_PATH} ({len(records)}절)")
    return records


def build_prompt(entry: dict[str, Any]) -> str:
    return f"""너는 고전 스토아 철학자이자 한자 자형학(갑골문/부수 3D 이미지 연상) 전문가, 영어 어원학자, 그리고 시니어 소프트웨어 아키텍트다.
아래 마르쿠스 아우렐리우스의 《명상록》({entry['id']}) 영어 원문을 분석하여, 반드시 지정된 JSON 형식으로만 응답하라.

[영어 원문]
{entry['en_text']}

[작성 규칙]
1. ko_trans: 원문의 철학적 어조를 살린 자연스럽고 명료한 한국어 직역.
2. hanja_breakdown: 이 구절의 핵심 철학 개념어 1~2개를 한자어(예: 內省(내성), 不動心(부동심))로 선정하고, 그 한자어에 포함된 **모든 글자를 단 한 글자도 누락하지 않고** 각각 부수·자형(조자 원리)과 머릿속에 그려지는 3D 입체 이미지로 분해하여 설명하라.
   형식 예시:
   [內省(내성)]
   • 內(안 내): 冂(멀 경 몸, 지붕/경계) + 入(들 입) → 경계 안쪽으로 발을 들여놓는 입체적 공간 이미지
   • 省(살필 성): 少(적을 소, 혹은 眉의 변형) + 目(눈 목) → 눈을 가늘게 뜨고 안쪽을 뚫어지게 응시하는 모습
3. eng_etymology: 원문 속 핵심 영어 단어 1~2개를 골라 라틴어/그리스어 어원(접두사 + 어근 + 접미사)과 원래 물리적 이미지가 어떻게 현재 뜻으로 확장되었는지 설명하라.
4. system_analogy: 소프트웨어 아키텍처, 예외 처리(try-catch), 네트워크/방화벽, 불변 객체(Immutable), 가비지 컬렉션, 자료구조 등 개발자 관점의 시스템 설계 및 코딩 비유로 2~4문장으로 통찰력 있게 풀어내라.

[출력 JSON 스키마]
{{
  "ko_trans": "문자열",
  "hanja_breakdown": "문자열",
  "eng_etymology": "문자열",
  "system_analogy": "문자열"
}}
"""


def extract_json_object(raw_text: str) -> dict[str, str]:
    text = raw_text.strip()
    # 코드 펜스 제거
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # 중괄호 블록 추출 재시도
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            raise
        parsed = json.loads(text[start : end + 1])

    result: dict[str, str] = {}
    for key in ("ko_trans", "hanja_breakdown", "eng_etymology", "system_analogy"):
        val = parsed.get(key, "")
        if isinstance(val, (list, dict)):
            val = json.dumps(val, ensure_ascii=False)
        result[key] = str(val).strip()
    return result


def call_ollama(
    entry: dict[str, Any],
    model: str,
    ollama_url: str,
    timeout: int = 180,
) -> dict[str, str]:
    payload = {
        "model": model,
        "prompt": build_prompt(entry),
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.4,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ollama_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return extract_json_object(body.get("response", ""))


def load_completed_ids(csv_path: Path) -> set[str]:
    if not csv_path.exists():
        return set()
    completed: set[str] = set()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row_id = (row.get("id") or "").strip()
            if row_id:
                completed.add(row_id)
    return completed


def enrich_to_csv(
    records: list[dict[str, Any]],
    model: str,
    ollama_url: str,
    limit: int | None = None,
    book_filter: int | None = None,
    retries: int = 2,
) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if book_filter is not None:
        records = [r for r in records if r.get("book") == book_filter]

    done_ids = load_completed_ids(CSV_OUTPUT_PATH)
    pending = [r for r in records if r["id"] not in done_ids]

    if limit is not None:
        pending = pending[:limit]

    print(
        f"[진행 현황] 전체 대상: {len(records)}절 | 이미 완료(건너뜀): {len(done_ids)}절 | "
        f"이번 실행 대상: {len(pending)}절 | 모델: {model}"
    )

    if not pending:
        print("[완료] 처리할 새로운 구절이 없습니다.")
        return

    file_exists = CSV_OUTPUT_PATH.exists() and CSV_OUTPUT_PATH.stat().st_size > 0
    mode = "a" if file_exists else "w"
    encoding = "utf-8" if file_exists else "utf-8-sig"

    with CSV_OUTPUT_PATH.open(mode, encoding=encoding, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if not file_exists:
            writer.writeheader()
            f.flush()

        for idx, entry in enumerate(pending, start=1):
            t0 = time.time()
            print(f"[{idx}/{len(pending)}] {entry['id']} 가공 중...", end=" ", flush=True)

            enriched: dict[str, str] | None = None
            last_err: Exception | None = None

            for attempt in range(1, retries + 2):
                try:
                    enriched = call_ollama(entry, model=model, ollama_url=ollama_url)
                    break
                except urllib.error.URLError as exc:
                    last_err = exc
                    print(f"\n[오류] Ollama 서버({ollama_url})에 연결할 수 없습니다: {exc}")
                    print("       Ollama가 실행 중인지 확인하세요 (예: `ollama serve` 및 `ollama pull gemma4`).")
                    return
                except Exception as exc:
                    last_err = exc
                    if attempt <= retries:
                        print(f"(재시도 {attempt}/{retries}: {exc})", end=" ", flush=True)
                        time.sleep(2)

            if enriched is None:
                print(f"실패! ({last_err}) -> 건너뜀")
                continue

            row = {
                "id": entry["id"],
                "en_text": entry["en_text"],
                "ko_trans": enriched["ko_trans"],
                "hanja_breakdown": enriched["hanja_breakdown"],
                "eng_etymology": enriched["eng_etymology"],
                "system_analogy": enriched["system_analogy"],
                "completed": "FALSE",
                "study_date": "",
                "my_note": "",
            }
            writer.writerow(row)
            f.flush()
            elapsed = time.time() - t0
            print(f"완료 ({elapsed:.1f}s)")

    print(f"\n[모든 작업 종료] 결과 파일: {CSV_OUTPUT_PATH}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="《명상록》 원문 수집 및 로컬 Ollama(Gemma 4) 4중 학습 데이터 생성기"
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("OLLAMA_MODEL", "gemma4"),
        help="사용할 Ollama 모델명 (기본값: 환경변수 OLLAMA_MODEL 또는 gemma4)",
    )
    parser.add_argument(
        "--ollama-url",
        default=os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate"),
        help="Ollama generate API URL",
    )
    parser.add_argument(
        "--fetch-only",
        action="store_true",
        help="원문 JSON만 다운로드/파싱하고 Ollama 호출은 건너뜁니다.",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="로컬 캐시를 무시하고 원문을 다시 다운로드합니다.",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="네트워크 다운로드 없이 샘플 5절을 사용합니다.",
    )
    parser.add_argument(
        "--local-txt",
        default=None,
        help="로컬에 내려받은 Gutenberg 원문 텍스트(pg2680.txt) 경로를 직접 파싱합니다.",
    )
    parser.add_argument(
        "--book",
        type=int,
        default=None,
        help="특정 권(1~12)만 가공합니다.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="이번 실행에서 처리할 최대 구절 수 (테스트용)",
    )
    args = parser.parse_args()

    records = ensure_raw_data(
        force_download=args.force_download,
        use_sample=args.sample,
        local_txt=args.local_txt,
    )

    if args.fetch_only:
        print("[종료] --fetch-only 옵션으로 원문 저장만 완료했습니다.")
        return 0

    enrich_to_csv(
        records=records,
        model=args.model,
        ollama_url=args.ollama_url,
        limit=args.limit,
        book_filter=args.book,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
