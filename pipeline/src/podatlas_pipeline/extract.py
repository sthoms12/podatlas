"""Structured JSON extraction using Qwen2.5-7B-Instruct / Qwen3-8B (vLLM or OpenAI-compatible API)."""

from __future__ import annotations

import json
import re
import time
from typing import Iterable

import httpx

from .models import EpisodeExtraction, TranscriptSegment

SYSTEM_PROMPT = """You are PodAtlas's precision editorial extractor.
Given a timestamped podcast episode transcript (formatted as [MM:SS] text), extract:
1. primaryCities: ONLY the 1-2 primary destination cities this episode is ABOUT.
   - STRICTLY IGNORE where the host lives, where the podcast is recorded, or sponsor headquarters.
   - If the episode is NOT meaningfully about a specific city, set isDestinationFocused=false and primaryCities=[].
2. summary: A crisp 1-2 sentence summary focused on what a traveler or history/food fan learns about the city.
3. books: Books explicitly recommended or discussed, with author, short host quote/reason, timestampSec, and endorsement ("strong_rec" if explicitly praised/recommended, "casual_mention" if mentioned in passing).
4. placesAndGear: Specific restaurants, cafes, temples, museums, neighborhoods (type "Landmark" or "Food"), or travel gear items (type "Gear") mentioned, with a helpful note, timestampSec, and endorsement ("strong_rec" or "casual_mention").

For every book and placesAndGear item, timestampSec MUST be the start time in seconds of the [MM:SS] transcript line where the item is mentioned, converted as minutes * 60 + seconds (for example, [14:00] -> 840, [68:30] -> 4110; [MM:SS] minutes can exceed 59). Do not leave 0 unless the mention is actually at [00:00] or the transcript has no timestamps.

Return ONLY valid JSON matching this schema:
{
  "isDestinationFocused": true,
  "primaryCities": [{"city": "Kyoto", "country": "Japan", "tagline": "Short city tagline"}],
  "summary": "1-2 sentence episode summary.",
  "books": [{"title": "Book Title", "author": "Author Name", "quote": "Why mentioned", "timestampSec": 840, "endorsement": "strong_rec"}],
  "placesAndGear": [{"name": "Place or Gear", "type": "Landmark|Food|Gear", "note": "Why notable", "timestampSec": 1120, "endorsement": "strong_rec"}]
}"""


def format_transcript_for_llm(
    segments: Iterable[TranscriptSegment],
    max_chars: int = 36000,
) -> str:
    """Render timestamped segments into compact [MM:SS] lines capped for 7B/8B context."""
    lines: list[str] = []
    total = 0
    for seg in segments:
        sec = int(seg.start)
        mm, ss = divmod(sec, 60)
        line = f"[{mm:02d}:{ss:02d}] {seg.text}"
        if total + len(line) + 1 > max_chars:
            break
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines)


def parse_llm_json(raw_text: str) -> EpisodeExtraction:
    """Parse raw LLM output (stripping markdown fences if present) into EpisodeExtraction."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]

    payload = json.loads(cleaned)
    return EpisodeExtraction.model_validate(payload)


class LLMExtractor:
    """OpenAI-compatible client targeting a local vLLM server (Colab) or hosted endpoint (e.g. Gemini)."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000/v1",
        api_key: str = "EMPTY",
        model: str = "Qwen/Qwen2.5-7B-Instruct",
        timeout: float = 90.0,
        max_chars: int = 36000,
        max_retries: int = 4,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_chars = max_chars
        self.max_retries = max(1, max_retries)

    def extract_episode(
        self,
        show_title: str,
        episode_title: str,
        segments: list[TranscriptSegment],
        subject_location: str | None = None,
    ) -> EpisodeExtraction:
        transcript_text = format_transcript_for_llm(segments, max_chars=self.max_chars)
        location_line = (
            f"RSS Subject Location Hint (<podcast:location>): {subject_location}\n"
            if subject_location
            else ""
        )
        user_prompt = (
            f"Show: {show_title}\n"
            f"Episode: {episode_title}\n"
            f"{location_line}\n"
            f"Transcript:\n{transcript_text}"
        )

        payload = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }

        last_exc: Exception | None = None
        data: dict = {}
        for attempt in range(self.max_retries):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(
                        f"{self.base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json=payload,
                    )
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries - 1:
                    retry_after = resp.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 2.0 ** (attempt + 1)
                    time.sleep(min(delay, 60.0))
                    continue
                resp.raise_for_status()
                data = resp.json()
                break
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                last_exc = exc
                if attempt < self.max_retries - 1:
                    time.sleep(2.0 ** (attempt + 1))
                    continue
                raise
        else:
            if last_exc is not None:
                raise last_exc

        content = data["choices"][0]["message"]["content"]
        return parse_llm_json(content)
