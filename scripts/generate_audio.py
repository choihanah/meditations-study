#!/usr/bin/env python3
"""
《명상록》 큐레이션 JSON(data/meditations_curated.json)의 영어 원문을
신경망 성우(edge-tts)로 MP3 오디오북 파일(docs/audio/book-X-Y.mp3)로 생성합니다.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

import edge_tts

ROOT_DIR = Path(__file__).resolve().parent.parent
INPUT_JSON = ROOT_DIR / "data" / "meditations_curated.json"
AUDIO_DIR = ROOT_DIR / "docs" / "audio"

VOICE = "en-US-AndrewNeural"
RATE = "-6%"


def id_to_slug(item_id: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", item_id.strip().lower()).strip("-")


async def synthesize_one(
    sem: asyncio.Semaphore, item: dict[str, str], force: bool = False
) -> tuple[str, int]:
    slug = id_to_slug(item["id"])
    out_path = AUDIO_DIR / f"{slug}.mp3"
    if out_path.exists() and out_path.stat().st_size > 1000 and not force:
        return slug, out_path.stat().st_size

    async with sem:
        communicate = edge_tts.Communicate(item["en_text"], voice=VOICE, rate=RATE)
        await communicate.save(str(out_path))
        size = out_path.stat().st_size
        if size < 500:
            raise RuntimeError(f"Generated audio too small for {item['id']} ({size} bytes)")
        return slug, size


async def main() -> int:
    force = "--force" in sys.argv[1:]
    items = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    sem = asyncio.Semaphore(4)
    tasks = [synthesize_one(sem, item, force=force) for item in items]
    results = await asyncio.gather(*tasks)

    total_kb = sum(size for _, size in results) / 1024
    print(f"[완료] 총 {len(results)}개 MP3 생성 완료 ({total_kb:.1f} KB) -> {AUDIO_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
