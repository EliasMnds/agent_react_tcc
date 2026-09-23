"""Testes unitários da Tool 6 — Folha de Processo (FP)."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path

from core.turn_memory import TurnMemory
from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool6_full_FP.fp_store import FpStore
from tools.tool6_full_FP.tool import ExportFpTool, FillFpFieldTool, GetFpStatusTool


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current


def _setup(tmp_dir: Path) -> None:
    ScenarioEngine.reset()
    FpStore.reset()
    TurnMemory.reset()
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    engine = ScenarioEngine(now_fn=clock.now)
    ScenarioEngine._instance = engine
    engine.ensure_process("CA01", "active")
    FpStore._instance = FpStore(output_dir=tmp_dir)


def test_fill_field_persists_json() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        _setup(tmp_dir)

        FillFpFieldTool().run(
            process_id="CA01",
            section="A",
            field="Data",
            value="12/07/2026",
            operator_confirmed=True,
        )

        json_path = tmp_dir / "CA01.json"
        assert json_path.exists()
        data = json.loads(json_path.read_text(encoding="utf-8"))
        assert len(data["fields"]) == 1
        assert data["fields"][0]["value"] == "12/07/2026"


def test_fill_field_rejects_without_confirmation() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        _setup(Path(tmp))
        try:
            FillFpFieldTool().run(
                process_id="CA01",
                section="A",
                field="Data",
                value="12/07/2026",
                operator_confirmed=False,
            )
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert "ask_user" in str(exc)


def test_get_status_pending_for_step_a1() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        _setup(Path(tmp))

        status = GetFpStatusTool().run(process_id="CA01")

        assert status.current_step_id == "A.1"
        assert status.pending_count >= 3
        pending_fields = {f.field for f in status.pending_fields}
        assert "Data" in pending_fields
        assert "Turno" in pending_fields


def test_export_fp_generates_json_and_pdf() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        _setup(tmp_dir)

        FillFpFieldTool().run(
            process_id="CA01",
            section="A",
            field="Data",
            value="12/07/2026",
            operator_confirmed=True,
        )
        result = ExportFpTool().run(process_id="CA01")

        assert Path(result.json_path).exists()
        assert Path(result.pdf_path).exists()
        assert result.field_count == 1


def test_three_truck_rows_in_json_and_pdf() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        _setup(tmp_dir)

        tool = FillFpFieldTool()
        for row_id in (1, 2, 3):
            tool.run(
                process_id="CA01",
                section="D",
                field="Ticket SB-10",
                value=f"T-{row_id:03d}",
                operator_confirmed=True,
                row_id=row_id,
            )
            tool.run(
                process_id="CA01",
                section="D",
                field="Caminhão / placa",
                value=f"CAM-{row_id}",
                operator_confirmed=True,
                row_id=row_id,
            )

        status = GetFpStatusTool().run(process_id="CA01")
        assert status.next_row_id == 4
        assert len(status.section_d_rows) == 3
        assert status.section_d_rows[0].fields["Ticket SB-10"] == "T-001"

        result = ExportFpTool().run(process_id="CA01")
        pdf_text = Path(result.pdf_path).read_bytes()
        assert b"Linha 1" in pdf_text
        assert b"Linha 2" in pdf_text
        assert b"Linha 3" in pdf_text
        data = json.loads(Path(result.json_path).read_text(encoding="utf-8"))
        d_rows = {e["row_id"] for e in data["fields"] if e["section"] == "D"}
        assert d_rows == {1, 2, 3}


def test_fill_aggregates_date_then_checklist() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        _setup(tmp_dir)

        FillFpFieldTool().run(
            process_id="CA01",
            section="A",
            field="Data",
            value="12/07/2026",
            operator_confirmed=True,
        )
        FillFpFieldTool().run(
            process_id="CA01",
            section="B",
            field="Checklist item 6 esq. — DDS + passagem de turno concluídos",
            value="sim",
            operator_confirmed=True,
        )

        data = json.loads((tmp_dir / "CA01.json").read_text(encoding="utf-8"))
        assert len(data["fields"]) == 2
        by_field = {e["field"]: e["value"] for e in data["fields"]}
        assert by_field["Data"] == "12/07/2026"
        assert by_field["Checklist item 6 esq. — DDS + passagem de turno concluídos"] == "sim"


def test_resumes_from_disk_json() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        leftover = tmp_dir / "CA01.json"
        leftover.write_text(
            json.dumps(
                {
                    "process_id": "CA01",
                    "started_at": "2026-07-12T08:00:00",
                    "fields": [
                        {
                            "section": "A",
                            "field": "Data",
                            "value": "12/07/2026",
                            "row_id": 0,
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        _setup(tmp_dir)

        status = GetFpStatusTool().run(process_id="CA01")

        assert status.filled_count == 1
        assert "Data" in {f.field for f in status.filled_fields}


def test_survives_store_reset_without_deleting_disk() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        _setup(tmp_dir)

        FillFpFieldTool().run(
            process_id="CA01",
            section="A",
            field="Data",
            value="12/07/2026",
            operator_confirmed=True,
        )

        FpStore.reset()
        FpStore._instance = FpStore(output_dir=tmp_dir)

        FillFpFieldTool().run(
            process_id="CA01",
            section="B",
            field="Checklist item 6 esq. — DDS + passagem de turno concluídos",
            value="sim",
            operator_confirmed=True,
        )

        data = json.loads((tmp_dir / "CA01.json").read_text(encoding="utf-8"))
        fields = {e["field"] for e in data["fields"]}
        assert fields == {
            "Data",
            "Checklist item 6 esq. — DDS + passagem de turno concluídos",
        }
        assert len(data["fields"]) == 2


def test_reset_session_on_start_keeps_fp_workdir() -> None:
    from simulation.engine import SimulationEngine
    from simulation.session import reset_session_on_start

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "CA01.json").write_text("{}", encoding="utf-8")
        (tmp_dir / "CA01.pdf").write_bytes(b"%PDF leftover")
        TurnMemory.get().fp_proposals.add("CA01:A:Data:0")
        FpStore._instance = FpStore(output_dir=tmp_dir)

        reset_session_on_start(fp_output_dir=tmp_dir)

        assert (tmp_dir / "CA01.json").exists()
        assert (tmp_dir / "CA01.pdf").exists()
        assert FpStore._instance is None
        assert SimulationEngine._instance is None
        assert TurnMemory.get().fp_proposals == set()


def test_reset_turn_clears_fp_store_and_files() -> None:
    from simulation.control import execute_command, parse_command_line
    from simulation.engine import SimulationEngine

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        _setup(tmp_dir)
        FillFpFieldTool().run(
            process_id="CA01",
            section="A",
            field="Data",
            value="12/07/2026",
            operator_confirmed=True,
        )
        assert (tmp_dir / "CA01.json").exists()

        cmd = parse_command_line("sim reset-turn", ui_mode="programador")
        assert cmd is not None
        result = execute_command(cmd, SimulationEngine.get())

        assert result.ok
        assert not (tmp_dir / "CA01.json").exists()
        assert FpStore._instance is None
