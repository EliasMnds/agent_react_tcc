"""Transcrição de áudio local via faster-whisper."""

from __future__ import annotations

from pathlib import Path

from rag.config import (
    get_settings,
    resolve_whisper_compute_type,
    resolve_whisper_device,
)

SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac"}

_whisper_model = None


def _get_whisper_model():
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model

    from faster_whisper import WhisperModel

    settings = get_settings()
    device = resolve_whisper_device(settings.whisper_device)
    compute_type = resolve_whisper_compute_type(
        settings.whisper_compute_type,
        device=device,
    )
    _whisper_model = WhisperModel(
        settings.whisper_model,
        device=device,
        compute_type=compute_type,
    )
    return _whisper_model


def _validate_audio_path(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {resolved}")

    if resolved.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_AUDIO_EXTENSIONS))
        raise ValueError(
            f"Formato não suportado: {resolved.suffix}. Use um de: {supported}"
        )
    return resolved


def transcribe_audio(path: Path) -> str:
    """Transcreve arquivo de áudio para texto em português."""
    audio_path = _validate_audio_path(path)
    settings = get_settings()
    model = _get_whisper_model()

    segments, _info = model.transcribe(
        str(audio_path),
        language=settings.whisper_language,
        beam_size=5,
    )
    text = " ".join(segment.text.strip() for segment in segments).strip()
    if not text:
        raise ValueError(f"Transcrição vazia para o arquivo: {audio_path}")

    return text
