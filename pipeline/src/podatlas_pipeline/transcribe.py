"""Transcription backends: local faster-whisper (GPU), Groq Whisper API, and Cloudflare Workers AI."""

from __future__ import annotations

import base64
import importlib.util
import subprocess
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import httpx
import numpy as np

from .models import TranscriptSegment

if TYPE_CHECKING:
    from .config import PipelineSettings


class QuotaExhaustedError(RuntimeError):
    """Raised when a hosted transcription API returns HTTP 429 after retries (e.g. daily Neurons exhausted)."""


class AudioTranscriber(Protocol):
    def transcribe_audio_url(self, audio_url: str, timeout: float = 120.0) -> list[TranscriptSegment]: ...


def decode_audio_ffmpeg(audio_path: Path, sample_rate: int = 16000) -> np.ndarray:
    """Decode any audio file to 16kHz mono float32 PCM via ffmpeg (avoids PyAV version conflicts)."""
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-threads",
        "0",
        "-i",
        str(audio_path),
        "-f",
        "s16le",
        "-ac",
        "1",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(sample_rate),
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(proc.stdout, np.int16).astype(np.float32) / 32768.0


def download_audio_file(audio_url: str, dest_path: Path, timeout: float = 120.0) -> Path:
    """Stream a remote podcast audio file directly to disk."""
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        with client.stream("GET", audio_url, headers={"User-Agent": "PodAtlas/0.1"}) as resp:
            resp.raise_for_status()
            content_type = (resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
            if content_type.startswith("text/") or content_type in {
                "application/json",
                "application/xml",
                "application/xhtml+xml",
            }:
                raise ValueError(f"Non-audio content-type '{content_type}' from {audio_url}")
            bytes_written = 0
            with dest_path.open("wb") as out:
                for chunk in resp.iter_bytes(chunk_size=65536):
                    out.write(chunk)
                    bytes_written += len(chunk)
    if bytes_written == 0:
        raise ValueError(f"Empty audio download (0 bytes) from {audio_url}")
    return dest_path


def transcode_audio_chunks(
    audio_path: Path,
    out_dir: Path,
    chunk_sec: int = 1200,
) -> list[tuple[Path, float]]:
    """Downmix audio to compact 16kHz mono 32kbps MP3 chunks for hosted Whisper APIs."""
    out_pattern = str(out_dir / "chunk_%03d.mp3")
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-y",
        "-i",
        str(audio_path),
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "32k",
        "-f",
        "segment",
        "-segment_time",
        str(chunk_sec),
        "-reset_timestamps",
        "1",
        out_pattern,
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.CalledProcessError as exc:
        stderr_lines = [
            line.strip()
            for line in (exc.stderr or b"").decode("utf-8", errors="replace").splitlines()
            if line.strip()
        ]
        detail = " | ".join(stderr_lines[-2:]) if stderr_lines else f"exit status {exc.returncode}"
        raise RuntimeError(f"ffmpeg failed (exit {exc.returncode}): {detail}") from exc
    chunks = sorted(out_dir.glob("chunk_*.mp3"))
    return [(path, float(idx * chunk_sec)) for idx, path in enumerate(chunks)]


class WhisperTranscriber:
    """Lazy-loading wrapper around faster-whisper for Google Colab L4/T4 GPUs."""

    def __init__(
        self,
        model_size: str = "large-v3-turbo",
        device: str = "cuda",
        compute_type: str = "float16",
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def _ensure_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]

            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        return self._model

    def transcribe_audio_url(self, audio_url: str, timeout: float = 120.0) -> list[TranscriptSegment]:
        """Stream an episode MP3 to a temp file, transcribe, and clean up immediately."""
        model = self._ensure_model()
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=True) as tmp:
            download_audio_file(audio_url, Path(tmp.name), timeout=timeout)
            return self.transcribe_file(Path(tmp.name), model=model)

    def transcribe_file(self, audio_path: Path, model=None) -> list[TranscriptSegment]:
        active_model = model or self._ensure_model()
        audio_array = decode_audio_ffmpeg(audio_path, sample_rate=16000)
        raw_segments, _info = active_model.transcribe(
            audio_array,
            language="en",
            vad_filter=True,
            beam_size=1,
        )
        return [
            TranscriptSegment(
                start=float(seg.start),
                end=float(seg.end),
                text=seg.text.strip(),
            )
            for seg in raw_segments
            if seg.text.strip()
        ]


class GroqWhisperTranscriber:
    """Hosted Whisper transcription via Groq's free OpenAI-compatible audio endpoint."""

    def __init__(
        self,
        api_key: str,
        model: str = "whisper-large-v3-turbo",
        base_url: str = "https://api.groq.com/openai/v1",
        chunk_sec: int = 1200,
        max_retries: int = 3,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.chunk_sec = chunk_sec
        self.max_retries = max_retries

    def transcribe_audio_url(self, audio_url: str, timeout: float = 180.0) -> list[TranscriptSegment]:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            raw_mp3 = download_audio_file(audio_url, tmp_path / "episode.mp3", timeout=timeout)
            chunks = transcode_audio_chunks(raw_mp3, tmp_path, chunk_sec=self.chunk_sec)
            all_segments: list[TranscriptSegment] = []
            for chunk_path, offset_sec in chunks:
                all_segments.extend(
                    self._transcribe_chunk(chunk_path, offset_sec=offset_sec, timeout=timeout)
                )
            return all_segments

    def _transcribe_chunk(
        self,
        chunk_path: Path,
        offset_sec: float = 0.0,
        timeout: float = 180.0,
    ) -> list[TranscriptSegment]:
        url = f"{self.base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                with chunk_path.open("rb") as fh, httpx.Client(timeout=timeout) as client:
                    resp = client.post(
                        url,
                        headers=headers,
                        data={
                            "model": self.model,
                            "language": "en",
                            "response_format": "verbose_json",
                        },
                        files={"file": (chunk_path.name, fh, "audio/mpeg")},
                    )
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries - 1:
                    retry_after = resp.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 2.0 ** (attempt + 1)
                    time.sleep(min(delay, 30.0))
                    continue
                if resp.status_code == 429:
                    raise QuotaExhaustedError(f"Groq Whisper rate limit / quota exhausted (HTTP 429) for {url}")
                resp.raise_for_status()
                payload = resp.json()
                return _parse_whisper_segments(payload, offset_sec=offset_sec)
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                last_exc = exc
                if attempt < self.max_retries - 1:
                    time.sleep(2.0 ** (attempt + 1))
                    continue
                raise
        if last_exc is not None:
            raise last_exc
        return []


class CloudflareWhisperTranscriber:
    """Hosted Whisper transcription via Cloudflare Workers AI REST API."""

    def __init__(
        self,
        account_id: str,
        api_token: str,
        model: str = "@cf/openai/whisper-large-v3-turbo",
        chunk_sec: int = 600,
        max_retries: int = 3,
    ) -> None:
        self.account_id = account_id
        self.api_token = api_token
        self.model = model
        self.chunk_sec = chunk_sec
        self.max_retries = max_retries

    def transcribe_audio_url(self, audio_url: str, timeout: float = 180.0) -> list[TranscriptSegment]:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            raw_mp3 = download_audio_file(audio_url, tmp_path / "episode.mp3", timeout=timeout)
            chunks = transcode_audio_chunks(raw_mp3, tmp_path, chunk_sec=self.chunk_sec)
            all_segments: list[TranscriptSegment] = []
            for chunk_path, offset_sec in chunks:
                all_segments.extend(
                    self._transcribe_chunk(chunk_path, offset_sec=offset_sec, timeout=timeout)
                )
            return all_segments

    def _transcribe_chunk(
        self,
        chunk_path: Path,
        offset_sec: float = 0.0,
        timeout: float = 180.0,
    ) -> list[TranscriptSegment]:
        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"
        headers = {"Authorization": f"Bearer {self.api_token}"}
        audio_b64 = base64.b64encode(chunk_path.read_bytes()).decode("ascii")
        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.post(
                        url,
                        headers=headers,
                        json={"audio": audio_b64, "language": "en"},
                    )
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries - 1:
                    time.sleep(2.0 ** (attempt + 1))
                    continue
                if resp.status_code == 429:
                    raise QuotaExhaustedError(
                        f"Cloudflare Workers AI quota / rate limit exhausted (HTTP 429) for {self.model}"
                    )
                resp.raise_for_status()
                body = resp.json()
                result = body.get("result") if isinstance(body, dict) else {}
                return _parse_whisper_segments(result or {}, offset_sec=offset_sec)
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                last_exc = exc
                if attempt < self.max_retries - 1:
                    time.sleep(2.0 ** (attempt + 1))
                    continue
                raise
        if last_exc is not None:
            raise last_exc
        return []


def _parse_whisper_segments(payload: dict, offset_sec: float = 0.0) -> list[TranscriptSegment]:
    """Parse segment timestamps from Groq verbose_json or Cloudflare Workers AI Whisper output."""
    segments: list[TranscriptSegment] = []
    raw_segments = payload.get("segments")
    if isinstance(raw_segments, list):
        for seg in raw_segments:
            if not isinstance(seg, dict):
                continue
            text = str(seg.get("text", "")).strip()
            if not text:
                continue
            start = max(0.0, float(seg.get("start", 0.0)) + offset_sec)
            end = max(start, float(seg.get("end", start)) + offset_sec)
            segments.append(TranscriptSegment(start=start, end=end, text=text))
    if not segments:
        full_text = str(payload.get("text", "")).strip()
        if full_text:
            segments.append(TranscriptSegment(start=offset_sec, end=offset_sec, text=full_text))
    return segments


def build_transcriber(
    settings: PipelineSettings,
    local_cls: type = WhisperTranscriber,
) -> tuple[AudioTranscriber | None, str]:
    """Select the active audio transcription backend based on PipelineSettings."""
    backend = settings.transcribe_backend.strip().lower()
    if backend == "skip_audio":
        return None, "skip_audio"
    if backend == "groq":
        if not settings.groq_api_key:
            return None, "skip_audio"
        return (
            GroqWhisperTranscriber(
                api_key=settings.groq_api_key,
                model=settings.groq_whisper_model,
            ),
            "groq_whisper",
        )
    if backend == "cloudflare":
        if not (settings.cloudflare_account_id and settings.cloudflare_api_token):
            return None, "skip_audio"
        return (
            CloudflareWhisperTranscriber(
                account_id=settings.cloudflare_account_id,
                api_token=settings.cloudflare_api_token,
                model=settings.cloudflare_whisper_model,
            ),
            "cloudflare_whisper",
        )
    if backend == "local":
        return (
            local_cls(
                model_size=settings.whisper_model,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            ),
            "faster_whisper",
        )

    # Auto mode: prefer configured hosted Whisper APIs, then local faster-whisper if installed, else skip audio.
    if settings.groq_api_key:
        return (
            GroqWhisperTranscriber(
                api_key=settings.groq_api_key,
                model=settings.groq_whisper_model,
            ),
            "groq_whisper",
        )
    if settings.cloudflare_account_id and settings.cloudflare_api_token:
        return (
            CloudflareWhisperTranscriber(
                account_id=settings.cloudflare_account_id,
                api_token=settings.cloudflare_api_token,
                model=settings.cloudflare_whisper_model,
            ),
            "cloudflare_whisper",
        )
    if local_cls is not WhisperTranscriber or importlib.util.find_spec("faster_whisper") is not None:
        return (
            local_cls(
                model_size=settings.whisper_model,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            ),
            "faster_whisper",
        )
    return None, "skip_audio"
