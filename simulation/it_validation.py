"""Validação de integridade IT × SimulationEngine (E2-T3)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from simulation.engine import SimulationEngine, inject_for_tests
from simulation.models import PlantConfig, PlantProcessConfig
from simulation.plant_config import load_plant_config
from tools.tool1_monitor_process.scenario_engine import CENARIOS_DIR, normalize_process_id

CA_IDS = [f"CA{i:02d}" for i in range(1, 11)]


def _warn(process_id: str, message: str) -> dict[str, str]:
    return {"process_id": process_id, "level": "warning", "message": message}


def _fail(process_id: str, message: str) -> dict[str, str]:
    return {"process_id": process_id, "level": "fail", "message": message}


def validate_it_document(process_id: str, data: dict[str, Any]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    doc = data.get("document") or {}
    if not doc.get("code"):
        issues.append(_fail(process_id, "document.code ausente"))
    sequences = data.get("sequences") or []
    if not sequences:
        issues.append(_fail(process_id, "sequences[] vazio"))
        return issues

    for sequence in sequences:
        for step in sequence.get("steps") or []:
            step_id = str(step.get("id") or "")
            if not step_id:
                issues.append(_fail(process_id, "passo sem id"))
            if not step.get("name"):
                issues.append(_fail(process_id, f"passo {step_id or '?'} sem name"))
            duration = step.get("duration") or {}
            if duration.get("typical") is None:
                issues.append(_fail(process_id, f"passo {step_id} sem duration.typical"))
            trigger = step.get("trigger") or {}
            if not trigger.get("type"):
                issues.append(_fail(process_id, f"passo {step_id} sem trigger.type"))
            sensors = step.get("sensors") or []
            if not sensors:
                issues.append(_warn(process_id, f"passo {step_id} sem sensors[]"))
            for sensor in sensors:
                sid = sensor.get("id")
                if not sid:
                    issues.append(_fail(process_id, f"passo {step_id} sensor sem id"))
                elif not (
                    sensor.get("decision_threshold")
                    or sensor.get("alert_threshold")
                    or sensor.get("threshold")
                ):
                    issues.append(
                        _warn(process_id, f"passo {step_id} sensor {sid} sem threshold")
                    )
            for field in step.get("fp_fields") or []:
                if not field.get("fill_type") or not field.get("fill_trigger"):
                    issues.append(
                        _warn(
                            process_id,
                            f"passo {step_id} FP '{field.get('field', '?')}' sem fill_type/fill_trigger",
                        )
                    )
    return issues


def validate_runtime(process_id: str) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    SimulationEngine.reset()
    plant = PlantConfig(
        processes=[
            PlantProcessConfig(
                process_id=process_id,
                status="active",
                profile=f"{process_id}/default",
            )
        ]
    )
    try:
        sim = inject_for_tests(plant=plant)
        sim.ensure_process(process_id, "active")
        sim.tick_all()
        sim.get_sensor_readings(process_id)
        sim.get_monitor_output(process_id)
    except FileNotFoundError as exc:
        issues.append(_fail(process_id, f"runtime: {exc}"))
    except Exception as exc:  # noqa: BLE001 — relatório de demo
        issues.append(_fail(process_id, f"runtime: {type(exc).__name__}: {exc}"))
    finally:
        SimulationEngine.reset()
    return issues


def validate_all(
    *,
    scenarios_dir: Path | None = None,
    plant_path: Path | None = None,
) -> dict[str, Any]:
    scenarios = scenarios_dir or CENARIOS_DIR
    plant = load_plant_config(plant_path)
    plant_ids = {entry.process_id for entry in plant.processes}

    findings: list[dict[str, str]] = []
    processes: dict[str, dict[str, Any]] = {}

    for pid in CA_IDS:
        path = scenarios / f"IT_{pid}.json"
        entry: dict[str, Any] = {
            "process_id": pid,
            "it_path": str(path),
            "ok": True,
        }
        if not path.is_file():
            findings.append(_fail(pid, "arquivo IT ausente"))
            entry["ok"] = False
            processes[pid] = entry
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            findings.append(_fail(pid, f"JSON inválido: {exc}"))
            entry["ok"] = False
            processes[pid] = entry
            continue

        issues = validate_it_document(pid, data)
        issues.extend(validate_runtime(pid))
        if pid not in plant_ids:
            issues.append(_warn(pid, "IT sem entry em plant_config"))
        fails = [i for i in issues if i["level"] == "fail"]
        entry["ok"] = not fails
        entry["issue_count"] = len(issues)
        processes[pid] = entry
        findings.extend(issues)

    for entry in plant.processes:
        if entry.process_id not in CA_IDS:
            findings.append(
                _warn(entry.process_id, "processo no plant_config sem IT CA01–CA10")
            )
        it_path = scenarios / f"IT_{normalize_process_id(entry.process_id)}.json"
        if not it_path.is_file():
            findings.append(
                _fail(entry.process_id, "plant_config aponta para IT inexistente")
            )

    fails = [i for i in findings if i["level"] == "fail"]
    warnings = [i for i in findings if i["level"] == "warning"]
    passed = sum(1 for p in processes.values() if p.get("ok"))
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "passed": passed,
        "total": len(CA_IDS),
        "fail_count": len(fails),
        "warning_count": len(warnings),
        "processes": processes,
        "findings": findings,
        "ok": not fails,
    }


def write_report(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
