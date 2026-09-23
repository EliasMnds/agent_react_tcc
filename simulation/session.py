"""Reset de simulação ao arrancar o Agent. A FP em disco permanece até reset-turn."""

from __future__ import annotations

from pathlib import Path

import config


def clear_fp_workdir(output_dir: Path | None = None) -> None:
    """Remove JSON/PDF de trabalho da Folha de Processo."""
    directory = output_dir
    if directory is None:
        from tools.tool6_full_FP.fp_store import FpStore

        if FpStore._instance is not None:
            directory = FpStore._instance._output_dir
        else:
            directory = config.FP_OUTPUT_DIR
    if not directory.exists():
        return
    for path in directory.glob("*.json"):
        path.unlink(missing_ok=True)
    for path in directory.glob("*.pdf"):
        path.unlink(missing_ok=True)


def reset_turn(fp_output_dir: Path | None = None) -> None:
    """Zera memória de alertas e a Folha de Processo do turno."""
    from core.turn_memory import TurnMemory
    from tools.tool6_full_FP.fp_store import FpStore

    TurnMemory.reset()
    clear_fp_workdir(fp_output_dir)
    FpStore.reset()


def reset_session_on_start(fp_output_dir: Path | None = None) -> None:
    """Novo processo Python: simulação e memória de turno zeradas. A FP em disco permanece."""
    from core.turn_memory import TurnMemory
    from simulation.engine import SimulationEngine
    from tools.tool6_full_FP.fp_store import FpStore

    _ = fp_output_dir  # API compatível; JSON da FP não é apagado no arranque.
    SimulationEngine.reset()
    FpStore.reset()
    TurnMemory.reset()
