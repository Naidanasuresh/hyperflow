"""Audio validation and safe temporary recording lifecycle management."""
from __future__ import annotations

import wave
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from app.errors import ApiError

ALLOWED_AUDIO_MIME_TYPES = frozenset({
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/vnd.wave",
})


@dataclass(frozen=True)
class WavMetadata:
    duration_ms: int
    sample_rate: int
    channels: int
    sample_width_bytes: int


def validate_audio_upload(
    audio_bytes: bytes,
    content_type: str | None,
    *,
    max_bytes: int,
    max_duration_ms: int,
) -> WavMetadata:
    if content_type:
        mime = content_type.split(";", 1)[0].strip().lower()
        if mime not in ALLOWED_AUDIO_MIME_TYPES:
            raise ApiError(
                415,
                "UNSUPPORTED_MEDIA_TYPE",
                "Only PCM WAV audio uploads are supported.",
            )

    if not audio_bytes:
        raise ApiError(400, "EMPTY_AUDIO", "The uploaded audio file is empty.")

    if len(audio_bytes) > max_bytes:
        raise ApiError(
            413,
            "PAYLOAD_TOO_LARGE",
            "The uploaded audio exceeds the maximum allowed size.",
        )

    if len(audio_bytes) < 12 or audio_bytes[:4] != b"RIFF" or audio_bytes[8:12] != b"WAVE":
        raise ApiError(400, "INVALID_WAV", "The uploaded file is not a valid WAV recording.")

    try:
        with wave.open(BytesIO(audio_bytes), "rb") as wav:
            if wav.getcomptype() != "NONE":
                raise ApiError(400, "UNSUPPORTED_AUDIO_CODEC", "Only uncompressed PCM WAV is supported.")
            frames = wav.getnframes()
            sample_rate = wav.getframerate()
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            if frames <= 0 or sample_rate <= 0 or channels not in (1, 2):
                raise ApiError(400, "INVALID_WAV_HEADER", "The WAV audio header is invalid.")
            duration_ms = round(frames * 1000 / sample_rate)
    except ApiError:
        raise
    except (wave.Error, EOFError) as exc:
        raise ApiError(400, "INVALID_WAV", "The uploaded file is not a valid PCM WAV recording.") from exc

    if duration_ms <= 0:
        raise ApiError(400, "EMPTY_AUDIO_DURATION", "The audio recording has no usable duration.")
    if duration_ms > max_duration_ms:
        raise ApiError(
            413,
            "AUDIO_DURATION_EXCEEDED",
            f"Audio duration exceeds the {max_duration_ms // 1000}s limit.",
        )
    return WavMetadata(
        duration_ms=duration_ms,
        sample_rate=sample_rate,
        channels=channels,
        sample_width_bytes=sample_width,
    )


class TempAudioRegistry:
    """Tracks active temporary `rec-*.wav` files and cleans stale/terminal files safely."""

    def __init__(self) -> None:
        self._active: set[Path] = set()

    def register_active(self, path: Path) -> None:
        self._active.add(path.resolve())

    def release_active(self, path: Path) -> None:
        self._active.discard(path.resolve())

    def cleanup_file(self, path: Path, *, is_release: bool, retain_debug: bool = False) -> bool:
        """Delete a temporary recording unless debug retention is explicitly allowed in non-release."""
        resolved = path.resolve()
        self.release_active(resolved)
        if retain_debug and not is_release:
            return False
        if resolved.exists() and resolved.is_file():
            resolved.unlink()
            return True
        return False

    def cleanup_stale_recordings(self, directory: Path) -> int:
        """Remove stale `rec-*.wav` files on startup without touching active recordings."""
        if not directory.exists():
            return 0
        removed = 0
        for candidate in directory.glob("rec-*.wav"):
            if candidate.resolve() in self._active:
                continue
            if candidate.is_file():
                candidate.unlink()
                removed += 1
        return removed


temp_audio_registry = TempAudioRegistry()
