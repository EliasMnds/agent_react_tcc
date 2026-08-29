"""Exportação da FP preenchida para PDF."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fpdf import FPDF

_SECTION_ORDER = ("A", "B", "D", "E", "G", "VCQ", "H")


def _group_fields(fields: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for entry in fields:
        section = entry.get("section", "?")
        grouped.setdefault(section, []).append(entry)
    return grouped


def write_fp_pdf(payload: dict[str, Any], output_path: Path) -> None:
    """Gera PDF simples agrupado por seção da FP."""
    pdf = FPDF()
    pdf.compress = False
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)

    process_id = payload.get("process_id", "")
    pdf.cell(0, 10, f"Folha de Processo - {process_id}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 6, f"Inicio do turno: {payload.get('started_at', '')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    grouped = _group_fields(payload.get("fields", []))
    sections = sorted(
        grouped.keys(),
        key=lambda s: (_SECTION_ORDER.index(s) if s in _SECTION_ORDER else 99, s),
    )

    for section in sections:
        entries = grouped[section]
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, _pdf_safe(f"Secao {section}"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9)

        if section == "D":
            rows: dict[int, list[dict[str, Any]]] = {}
            for entry in entries:
                row_id = int(entry.get("row_id", 0))
                rows.setdefault(row_id, []).append(entry)
            for row_id in sorted(rows.keys()):
                if row_id > 0:
                    pdf.set_font("Helvetica", "B", size=9)
                    pdf.set_x(pdf.l_margin)
                    pdf.multi_cell(0, 6, f"  Linha {row_id}")
                    pdf.set_font("Helvetica", size=9)
                for entry in rows[row_id]:
                    _write_field_line(pdf, entry)
        else:
            for entry in entries:
                _write_field_line(pdf, entry)

        pdf.ln(2)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))


def _write_field_line(pdf: FPDF, entry: dict[str, Any]) -> None:
    field_name = _pdf_safe(str(entry.get("field", "")))
    value = _pdf_safe(str(entry.get("value", "")))
    filled_at = _pdf_safe(str(entry.get("filled_at", "")))
    line = f"  - {field_name}: {value}"
    if filled_at:
        line += f"  ({filled_at})"
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, 5, line)


def _pdf_safe(text: str) -> str:
    """Helvetica core font: ASCII aproximado (FP da banca usa acentos em nomes de campo)."""
    import unicodedata

    normalized = unicodedata.normalize("NFKD", str(text))
    stripped = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return stripped.encode("ascii", "replace").decode("ascii")
