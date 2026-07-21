"""Extração, normalização e resolução de escopo por código de procedimento (CAxx)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal, Protocol

from llama_index.core.vector_stores import FilterCondition, MetadataFilter, MetadataFilters


class CompletionLLM(Protocol):
    def complete(self, prompt: str) -> str: ...


PROCEDIMENTO_PATTERN = re.compile(r"(?i)CA[-\s]?(\d{2})")
PROCEDIMENTO_DESCONHECIDO = "DESCONHECIDO"
PROCEDIMENTOS_CATALOG_FILENAME = "procedimentos.json"
TEXT_HEADER_CHARS = 500

ScopeSource = Literal["regex", "llm", "none"]

SCOPE_LLM_PROMPT = """\
Você identifica códigos de procedimento operacional (formato CAxx) em perguntas sobre documentação interna.

Procedimentos disponíveis no corpus (use somente estes códigos):
{catalog}

Pergunta do usuário:
{question}

Responda APENAS com JSON válido, sem markdown, no formato:
{{"procedimentos": ["CA01"], "confidence": "high"}}

Regras:
- Inclua somente códigos da lista acima que sejam relevantes para a pergunta.
- Se a pergunta for genérica ou ambígua, retorne {{"procedimentos": [], "confidence": "low"}}.
- Não invente códigos que não estejam na lista.
- Use códigos normalizados (ex.: CA01, CA02).
"""


def normalize_procedimento(raw: str) -> str:
    """Normaliza variantes como CA-01, ca 01 → CA01."""
    match = PROCEDIMENTO_PATTERN.search(raw)
    if not match:
        raise ValueError(f"Código de procedimento inválido: {raw!r}")
    return f"CA{match.group(1)}"


def _first_procedimento_match(text: str) -> str | None:
    match = PROCEDIMENTO_PATTERN.search(text)
    if not match:
        return None
    return f"CA{match.group(1)}"


def extract_procedimento_from_parent_dir(path: Path) -> str | None:
    """Extrai código da pasta pai (ex.: processo_ouro/CA01/DOC_CA01_RT_FP_PDS.pdf)."""
    for part in reversed(path.parts):
        match = re.fullmatch(r"(?i)CA(\d{2})", part)
        if match:
            return f"CA{match.group(1)}"
    return None


def extract_procedimento_from_filename(path: Path) -> str | None:
    """Extrai código do nome do arquivo (ex.: CA01.pdf, POP_CA-02_v1.docx)."""
    return _first_procedimento_match(path.stem)


def extract_procedimento_from_text(text: str) -> str | None:
    """Fallback: busca código no cabeçalho do documento."""
    header = text[:TEXT_HEADER_CHARS]
    return _first_procedimento_match(header)


def extract_procedimentos_from_question(question: str) -> list[str]:
    """Extrai todos os códigos mencionados na pergunta (determinístico)."""
    seen: set[str] = set()
    result: list[str] = []
    for match in PROCEDIMENTO_PATTERN.finditer(question):
        code = f"CA{match.group(1)}"
        if code not in seen:
            seen.add(code)
            result.append(code)
    return result


def resolve_document_procedimento(*, file_path: Path | None, text: str) -> str:
    """Resolve procedimento de um documento (pasta → filename → cabeçalho → DESCONHECIDO)."""
    if file_path is not None:
        from_parent = extract_procedimento_from_parent_dir(file_path)
        if from_parent:
            return from_parent

        from_filename = extract_procedimento_from_filename(file_path)
        if from_filename:
            return from_filename

    from_text = extract_procedimento_from_text(text)
    if from_text:
        return from_text

    return PROCEDIMENTO_DESCONHECIDO


def document_file_path(metadata: dict) -> Path | None:
    """Obtém Path do arquivo a partir dos metadados do Document."""
    for key in ("file_path", "file_name", "filename"):
        value = metadata.get(key)
        if value:
            return Path(str(value))
    return None


def build_procedimento_filters(procedimentos: list[str]) -> MetadataFilters | None:
    """Monta MetadataFilters para um ou mais procedimentos."""
    if not procedimentos:
        return None

    filters = [
        MetadataFilter(key="procedimento", value=code) for code in procedimentos
    ]
    condition = (
        FilterCondition.AND if len(filters) == 1 else FilterCondition.OR
    )
    return MetadataFilters(filters=filters, condition=condition)


def procedimentos_catalog_path(chroma_path: Path) -> Path:
    return chroma_path / PROCEDIMENTOS_CATALOG_FILENAME


def save_procedimentos_catalog(chroma_path: Path, procedimentos: list[str]) -> None:
    """Persiste catálogo de códigos conhecidos para o fallback LLM."""
    chroma_path.mkdir(parents=True, exist_ok=True)
    known = sorted(
        {code for code in procedimentos if code != PROCEDIMENTO_DESCONHECIDO}
    )
    catalog_path = procedimentos_catalog_path(chroma_path)
    catalog_path.write_text(
        json.dumps({"procedimentos": known}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_procedimentos_catalog(chroma_path: Path) -> list[str]:
    """Carrega catálogo persistido na ingestão."""
    catalog_path = procedimentos_catalog_path(chroma_path)
    if not catalog_path.exists():
        return []

    try:
        data = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []

    procedimentos = data.get("procedimentos", [])
    if not isinstance(procedimentos, list):
        return []

    return [str(code) for code in procedimentos]


def _parse_scope_llm_response(raw: str, known: set[str]) -> list[str]:
    """Extrai lista de procedimentos da resposta JSON do LLM."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2:
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []

    procedimentos = data.get("procedimentos", [])
    if not isinstance(procedimentos, list):
        return []

    result: list[str] = []
    seen: set[str] = set()
    for item in procedimentos:
        try:
            code = normalize_procedimento(str(item))
        except ValueError:
            continue
        if code in known and code not in seen:
            seen.add(code)
            result.append(code)
    return result


def resolve_scope_with_llm(
    question: str,
    llm: CompletionLLM,
    *,
    catalog: list[str],
) -> list[str]:
    """Fallback LLM: infere procedimentos quando regex não encontra código na pergunta."""
    if not catalog:
        return []

    known = set(catalog)
    catalog_str = ", ".join(sorted(known))
    prompt = SCOPE_LLM_PROMPT.format(catalog=catalog_str, question=question)
    response = llm.complete(prompt)
    return _parse_scope_llm_response(str(response), known)
