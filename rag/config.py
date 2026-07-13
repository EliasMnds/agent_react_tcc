"""Configuração centralizada via variáveis de ambiente."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOCS_DIR = PROJECT_ROOT / "data" / "processo_ouro"


@dataclass(frozen=True)
class Settings:
    embed_model: str
    chroma_path: Path
    chroma_collection: str
    docs_dir: Path
    similarity_top_k: int
    scope_llm_fallback: bool
    whisper_model: str
    whisper_language: str
    whisper_device: str
    whisper_compute_type: str


def _resolve_path(path_value: str, *, default: Path) -> Path:
    path = Path(path_value).expanduser() if path_value else default
    if not path.is_absolute():
        path = (PROJECT_ROOT / path).resolve()
    else:
        path = path.resolve()
    return path


def _env_bool(name: str, *, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def resolve_whisper_device(device: str) -> str:
    if device != "auto":
        return device
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"


def resolve_whisper_compute_type(compute_type: str, *, device: str) -> str:
    if compute_type != "auto":
        return compute_type
    return "float16" if device == "cuda" else "int8"


def get_settings() -> Settings:
    return Settings(
        embed_model=os.getenv("EMBED_MODEL", "BAAI/bge-m3"),
        chroma_path=_resolve_path(
            os.getenv("CHROMA_PATH", "./chroma_db"),
            default=PROJECT_ROOT / "chroma_db",
        ),
        chroma_collection=os.getenv("CHROMA_COLLECTION", "ouro_docs"),
        docs_dir=_resolve_path(
            os.getenv("DOCS_DIR", "./data/processo_ouro"),
            default=DEFAULT_DOCS_DIR,
        ),
        similarity_top_k=int(os.getenv("SIMILARITY_TOP_K", "3")),
        scope_llm_fallback=_env_bool("SCOPE_LLM_FALLBACK", default=True),
        whisper_model=os.getenv("WHISPER_MODEL", "small"),
        whisper_language=os.getenv("WHISPER_LANGUAGE", "pt"),
        whisper_device=os.getenv("WHISPER_DEVICE", "auto"),
        whisper_compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "auto"),
    )
