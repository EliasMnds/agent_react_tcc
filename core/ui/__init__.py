"""Factory de interface do agente (operador vs programador)."""

from __future__ import annotations

from core.ui.base import AgentUI
from core.ui.operador import OperadorUI
from core.ui.programador import ProgramadorUI

_ui: AgentUI | None = None

_VALID_MODES = frozenset({"operador", "programador"})


def init_ui(mode: str) -> AgentUI:
    """Inicializa o singleton de UI conforme o modo."""
    global _ui
    if mode not in _VALID_MODES:
        raise ValueError(f"Modo inválido: {mode!r}. Use 'operador' ou 'programador'.")
    if mode == "operador":
        _ui = OperadorUI()
    else:
        _ui = ProgramadorUI()
    return _ui


def get_ui() -> AgentUI:
    """Retorna a instância de UI ativa."""
    if _ui is None:
        return init_ui("operador")
    return _ui
