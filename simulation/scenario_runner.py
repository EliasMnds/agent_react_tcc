"""Execução reprodutível de cenário sem LLM (E2-T2)."""

from __future__ import annotations

from simulation.engine import SimulationEngine, inject_for_tests
from simulation.models import PlantConfig, PlantProcessConfig
from simulation.plant_config import load_plant_config, resolve_plant_config_path

DEMO_SCRIPT = """\
Roteiro banca (~5 min) — modo operador

1. python main.py --mode operador --plant banca
2. Primeiro ciclo: aviso de CA02 (mancal ~71 °C). CA07 permanece idle.
3. /sim status
   — lista os 10 processos; só o CA02 deve marcar atenção.
4. /sim advance CA01 --minutes 13
   — no próximo ciclo o agente notifica A.1 → A.2.
5. (opcional) /sim set CA03 SEN-CON-02 68 warning
   — segundo desvio ao vivo.
"""


def snapshot_eval(
    *,
    plant: PlantConfig,
    ticks: int = 1,
) -> dict:
    """Gera snapshot monitor+sensors sem LLM."""
    SimulationEngine.reset()
    sim = inject_for_tests(plant=plant)
    for entry in plant.processes:
        sim.ensure_process(entry.process_id, entry.status)
    for _ in range(max(1, ticks)):
        sim.tick_all()
    monitor = sim.get_monitor_output()
    sensors = {
        proc.process_id: sim.get_sensor_readings(proc.process_id).model_dump()
        for proc in monitor.processes
    }
    return {
        "monitor": monitor.model_dump(),
        "sensors": sensors,
    }


def plant_for_process_profile(process_id: str, profile_name: str) -> PlantConfig:
    pid = process_id.upper()
    if not pid.startswith("CA"):
        pid = f"CA{pid}"
    ref = profile_name if "/" in profile_name else f"{pid}/{profile_name}"
    return PlantConfig(
        processes=[
            PlantProcessConfig(process_id=pid, status="active", profile=ref),
        ]
    )


def load_plant(spec: str | None) -> PlantConfig:
    return load_plant_config(resolve_plant_config_path(spec))


def demo_script_text() -> str:
    return DEMO_SCRIPT.strip()
