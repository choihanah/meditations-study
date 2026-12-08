#!/usr/bin/env python3
"""
《명상록》 큐레이션 JSON(data/meditations_curated.json)을
Google Sheets 업로드용 CSV(output/meditations_sheets.csv)로 변환·검증합니다.
Ollama나 외부 패키지 없이 Python 표준 라이브러리만으로 동작합니다.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
INPUT_JSON = ROOT_DIR / "data" / "meditations_curated.json"
OUTPUT_DIR = ROOT_DIR / "output"
OUTPUT_CSV = OUTPUT_DIR / "meditations_sheets.csv"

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

REQUIRED_CONTENT_FIELDS = [
    "id",
    "en_text",
    "ko_trans",
    "hanja_breakdown",
    "eng_etymology",
    "system_analogy",
]


def build_csv() -> int:
    if not INPUT_JSON.exists():
        print(f"[오류] 입력 파일을 찾을 수 없습니다: {INPUT_JSON}", file=sys.stderr)
        return 1

    items = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    if not isinstance(items, list) or not items:
        print("[오류] JSON 최상위는 비어 있지 않은 배열이어야 합니다.", file=sys.stderr)
        return 1

    seen_ids: set[str] = set()
    rows: list[dict[str, str]] = []

    for idx, item in enumerate(items, start=1):
        for field in REQUIRED_CONTENT_FIELDS:
            val = str(item.get(field, "")).strip()
            if not val:
                print(f"[오류] {idx}번째 항목의 '{field}' 필드가 비어 있습니다.", file=sys.stderr)
                return 1

        item_id = str(item["id"]).strip()
        if item_id in seen_ids:
            print(f"[오류] 중복된 id가 있습니다: {item_id}", file=sys.stderr)
            return 1
        seen_ids.add(item_id)

        rows.append(
            {
                "id": item_id,
                "en_text": str(item["en_text"]).strip(),
                "ko_trans": str(item["ko_trans"]).strip(),
                "hanja_breakdown": str(item["hanja_breakdown"]).strip(),
                "eng_etymology": str(item["eng_etymology"]).strip(),
                "system_analogy": str(item["system_analogy"]).strip(),
                "completed": "FALSE",
                "study_date": "",
                "my_note": "",
            }
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)

    # 생성된 CSV 재파싱 검증
    with OUTPUT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != CSV_COLUMNS:
            print(f"[오류] 헤더 불일치: {reader.fieldnames}", file=sys.stderr)
            return 1
        parsed = list(reader)
        if len(parsed) != len(rows):
            print(f"[오류] 행 수 불일치: {len(parsed)} != {len(rows)}", file=sys.stderr)
            return 1

    print(f"[완료] {OUTPUT_CSV} 생성 및 검증 성공 (총 {len(rows)}절, 9개 컬럼)")
    return 0


if __name__ == "__main__":
    raise SystemExit(build_csv())
