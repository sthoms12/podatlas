"""Structured JSON extraction using Qwen2.5-7B-Instruct / Qwen3-8B (vLLM or OpenAI-compatible API)."""

from __future__ import annotations

from dataclasses import dataclass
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
   - If the episode is NOT meaningfully about a specific city, set isDestinationFocused=false, primaryCities=[], summary="", books=[], and placesAndGear=[] immediately without extracting any books or places.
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

TRIAGE_SYSTEM_PROMPT = """You are PodAtlas's fast episode triage classifier.
Given a podcast show title, episode title, optional RSS location hint, short description, and opening transcript excerpt, decide whether this episode is meaningfully ABOUT 1-2 specific destination CITIES (for travelers or city history/food fans).

Rules:
- Return false for episodes about pop culture, movies, romance novels, generic cooking/recipes, wine science, broad national/mythological topics without a specific focus city, or general travel tips (like off-season travel) with no primary city.
- Strictly ignore where the host lives, where the podcast is recorded, or sponsor headquarters.
- When genuinely uncertain whether an episode focuses on a specific city, return true so the full extractor can decide.

Return ONLY valid JSON:
{"isDestinationFocused": true}"""


def _normalize_reasoning_effort(model: str, effort: str) -> str:
    """Normalize reasoning_effort for OpenAI-compatible Gemini endpoints.

    Gemini 4 models (e.g. gemini-4-hydrogen) reject "minimal" with HTTP 400; fall back to "low".
    """
    cleaned = (effort or "").strip().lower()
    if not cleaned:
        return ""
    if cleaned == "minimal" and model.strip().lower().startswith("gemini-4-"):
        return "low"
    return cleaned


@dataclass
class LLMUsageStats:
    """Cumulative token usage and request counts recorded by LLMExtractor."""

    requests: int = 0
    triage_requests: int = 0
    extract_requests: int = 0
    triage_skipped: int = 0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    total_tokens: int = 0

    def record(self, usage: dict | None, *, kind: str) -> None:
        self.requests += 1
        if kind == "triage":
            self.triage_requests += 1
        else:
            self.extract_requests += 1
        if not isinstance(usage, dict):
            return
        self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        self.completion_tokens += int(usage.get("completion_tokens") or 0)
        self.total_tokens += int(usage.get("total_tokens") or 0)
        prompt_details = usage.get("prompt_tokens_details")
        if isinstance(prompt_details, dict):
            self.cached_tokens += int(prompt_details.get("cached_tokens") or 0)
        completion_details = usage.get("completion_tokens_details")
        if isinstance(completion_details, dict):
            self.reasoning_tokens += int(completion_details.get("reasoning_tokens") or 0)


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


def _extract_json_object(raw_text: str) -> dict:
    """Extract and decode a JSON object from raw LLM output (stripping markdown fences if present)."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def parse_llm_json(raw_text: str) -> EpisodeExtraction:
    """Parse raw LLM output (stripping markdown fences if present) into EpisodeExtraction."""
    payload = _extract_json_object(raw_text)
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
        reasoning_effort: str = "",
        triage_model: str = "",
        triage_reasoning_effort: str = "",
        triage_intro_chars: int = 2000,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_chars = max_chars
        self.max_retries = max(1, max_retries)
        self.reasoning_effort = reasoning_effort
        self.triage_model = triage_model
        self.triage_reasoning_effort = triage_reasoning_effort
        self.triage_intro_chars = max(0, triage_intro_chars)
        self.usage = LLMUsageStats()

    def _post_chat_completion(self, payload: dict, *, kind: str) -> str:
        """Send a chat completion request with retry/backoff and record token usage."""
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

        self.usage.record(data.get("usage"), kind=kind)
        return data["choices"][0]["message"]["content"]

    def triage_episode(
        self,
        show_title: str,
        episode_title: str,
        description: str = "",
        subject_location: str | None = None,
        segments: list[TranscriptSegment] | None = None,
    ) -> bool:
        """Cheaply classify whether an episode is likely destination-city focused.

        Fails open (returns True) on unparseable output so valid city episodes are never dropped.
        """
        target_model = self.triage_model or self.model
        effort = _normalize_reasoning_effort(
            target_model,
            self.triage_reasoning_effort or self.reasoning_effort,
        )
        location_line = (
            f"RSS Subject Location Hint (<podcast:location>): {subject_location}\n"
            if subject_location
            else ""
        )
        desc_snippet = (description or "").strip()[:600]
        desc_line = f"Description: {desc_snippet}\n" if desc_snippet else ""
        intro_text = (
            format_transcript_for_llm(segments, max_chars=self.triage_intro_chars)
            if segments and self.triage_intro_chars > 0
            else ""
        )
        intro_section = f"\nOpening Transcript Excerpt:\n{intro_text}" if intro_text else ""

        user_prompt = (
            f"Show: {show_title}\n"
            f"Episode: {episode_title}\n"
            f"{location_line}"
            f"{desc_line}"
            f"{intro_section}"
        )

        payload: dict = {
            "model": target_model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": TRIAGE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        if effort:
            payload["reasoning_effort"] = effort

        content = self._post_chat_completion(payload, kind="triage")
        try:
            parsed = _extract_json_object(content)
        except Exception:
            return True
        if not isinstance(parsed, dict) or "isDestinationFocused" not in parsed:
            return True
        value = parsed["isDestinationFocused"]
        if isinstance(value, bool):
            if not value:
                self.usage.triage_skipped += 1
            return value
        return True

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

        payload: dict = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        effort = _normalize_reasoning_effort(self.model, self.reasoning_effort)
        if effort:
            payload["reasoning_effort"] = effort

        content = self._post_chat_completion(payload, kind="extract")
        return parse_llm_json(content)
