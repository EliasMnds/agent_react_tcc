"""Parser de thresholds textuais dos ITs para faixas e status de sensores."""

from __future__ import annotations

import re
from dataclasses import dataclass

_RANGE_PATTERN = re.compile(
    r"(?P<low>\d+(?:[.,]\d+)?)\s*(?:–|-|a)\s*(?P<high>\d+(?:[.,]\d+)?)\s*(?P<unit>%|°C|C|t|h|kW|ppm|μg/m³|ug/m3|mg/L|g Au/t C|mm/s|kPa|L/min)?",
    re.IGNORECASE,
)
_LESS_THAN_PATTERN = re.compile(
    r"(?:<|≤|<=)\s*(?P<limit>\d+(?:[.,]\d+)?)\s*(?P<unit>%|°C|C|t|h|kW|ppm|μg/m³|ug/m3|mg/L|g Au/t C|mm/s|kPa|L/min)?",
    re.IGNORECASE,
)
_GREATER_THAN_PATTERN = re.compile(
    r"(?:>|≥|>=)\s*(?P<limit>\d+(?:[.,]\d+)?)\s*(?P<unit>%|°C|C|t|h|kW|ppm|μg/m³|ug/m3|mg/L|g Au/t C|mm/s|kPa|L/min)?",
    re.IGNORECASE,
)
_UNIT_IN_PARENS = re.compile(
    r"\((?P<unit>°C|C|t|h|kW|ppm|%|μg/m³|ug/m3|mg/L|mm/s|kPa|L/min)\)",
    re.IGNORECASE,
)
_ALERT_CRITICAL_PAIR = re.compile(
    r"(?:≥|>=)\s*(?P<alert>\d+(?:[.,]\d+)?)\s*°?\s*C.*?/.*?≥\s*(?P<critical>\d+(?:[.,]\d+)?)\s*°?\s*C",
    re.IGNORECASE,
)
_GREATER_THAN_ALERT = re.compile(
    r"(?:≥|>=)\s*(?P<limit>\d+(?:[.,]\d+)?)\s*(?P<unit>°C|C|μg/m³|ug/m3|ppm|mg/L|mm/s|kPa|L/min|%|t|h|kW)?",
    re.IGNORECASE,
)
_BARE_LESS_THAN = re.compile(
    r"(?:^|[\s|])<(?P<limit>\d+(?:[.,]\d+)?)(?:\s|$|[\s|])",
    re.IGNORECASE,
)


@dataclass
class ParsedThresholds:
    expected_range: str
    nominal_value: float
    warning_limit: float | None = None
    critical_limit: float | None = None
    normal_low: float | None = None
    normal_high: float | None = None
    unit: str = ""
    warn_below: bool = False


def _to_float(value: str) -> float:
    return float(value.replace(",", "."))


def extract_unit_from_variable(variable: str) -> str:
    match = _UNIT_IN_PARENS.search(variable)
    if not match:
        return ""
    unit = match.group("unit")
    if unit.lower() in {"c", "°c"}:
        return "C"
    if unit.lower() in {"ug/m3", "μg/m³"}:
        return "ug/m3"
    return unit


def _normalize_unit(unit: str) -> str:
    if not unit:
        return ""
    cleaned = unit.strip()
    if cleaned in {"°C", "C"}:
        return "C"
    if cleaned.lower() in {"ug/m3", "μg/m³"}:
        return "ug/m3"
    return cleaned


def format_expected_range(parsed: ParsedThresholds) -> str:
    return parsed.expected_range


def parse_thresholds(
    *,
    thresholds_text: list[str],
    variable: str = "",
    fallback_unit: str = "",
) -> ParsedThresholds:
    """Infere faixa nominal e limites a partir de textos do IT."""
    unit = _normalize_unit(fallback_unit) or extract_unit_from_variable(variable)
    joined = " | ".join(text for text in thresholds_text if text).strip()

    if not joined:
        return ParsedThresholds(
            expected_range="n/d",
            nominal_value=0.0,
            unit=unit,
        )

    pair = _ALERT_CRITICAL_PAIR.search(joined)
    if pair:
        alert = _to_float(pair.group("alert"))
        critical = _to_float(pair.group("critical"))
        nominal = max(alert - 10.0, 0.0)
        expected = f"0-{alert:.0f} {unit}".strip()
        return ParsedThresholds(
            expected_range=expected,
            nominal_value=nominal,
            warning_limit=alert,
            critical_limit=critical,
            normal_low=0.0,
            normal_high=alert - 0.1,
            unit=unit,
        )

    range_match = _RANGE_PATTERN.search(joined)
    if range_match:
        low = _to_float(range_match.group("low"))
        high = _to_float(range_match.group("high"))
        parsed_unit = _normalize_unit(range_match.group("unit") or unit)
        nominal = (low + high) / 2.0
        expected = f"{low:g}-{high:g} {parsed_unit}".strip()
        return ParsedThresholds(
            expected_range=expected,
            nominal_value=nominal,
            normal_low=low,
            normal_high=high,
            unit=parsed_unit,
        )

    less_match = _LESS_THAN_PATTERN.search(joined)
    if less_match:
        limit = _to_float(less_match.group("limit"))
        parsed_unit = _normalize_unit(less_match.group("unit") or unit)
        nominal = max(limit * 0.6, 0.0)
        expected = f"< {limit:g} {parsed_unit}".strip()
        warn_below = bool(re.search(r"alerta\s*<", joined, re.IGNORECASE))
        return ParsedThresholds(
            expected_range=expected,
            nominal_value=limit * 1.2 if warn_below else nominal,
            warning_limit=limit,
            normal_high=None if warn_below else (limit - 0.1 if limit > 0 else None),
            normal_low=limit if warn_below else None,
            unit=parsed_unit,
            warn_below=warn_below,
        )

    bare_less = _BARE_LESS_THAN.search(f" {joined} ")
    if bare_less and not less_match:
        limit = _to_float(bare_less.group("limit"))
        nominal = max(limit * 0.85, 0.0)
        expected = f"< {limit:g} {unit}".strip() if unit else f"< {limit:g}"
        return ParsedThresholds(
            expected_range=expected,
            nominal_value=nominal,
            warning_limit=limit,
            normal_high=limit - 0.1 if limit > 0 else None,
            unit=unit,
        )

    greater_alert = _GREATER_THAN_ALERT.search(joined)
    if greater_alert:
        limit = _to_float(greater_alert.group("limit"))
        parsed_unit = _normalize_unit(greater_alert.group("unit") or unit)
        nominal = max(limit * 0.55, 0.0)
        is_upper_bound = (
            parsed_unit in {"ug/m3", "ppm", "mg/L", "C", "%"}
            or "alerta" in joined.lower()
            or "leituras" in joined.lower()
        )
        if is_upper_bound:
            expected = f"0-{limit:g} {parsed_unit}".strip()
            return ParsedThresholds(
                expected_range=expected,
                nominal_value=nominal,
                warning_limit=limit,
                normal_low=0.0,
                normal_high=max(limit - 0.1, 0.0),
                unit=parsed_unit,
            )
        expected = f">= {limit:g} {parsed_unit}".strip()
        return ParsedThresholds(
            expected_range=expected,
            nominal_value=limit * 1.2,
            warning_limit=limit,
            normal_low=limit,
            unit=parsed_unit,
        )

    greater_match = _GREATER_THAN_PATTERN.search(joined)
    if greater_match:
        limit = _to_float(greater_match.group("limit"))
        parsed_unit = _normalize_unit(greater_match.group("unit") or unit)
        nominal = limit * 1.2
        expected = f">= {limit:g} {parsed_unit}".strip()
        return ParsedThresholds(
            expected_range=expected,
            nominal_value=nominal,
            warning_limit=limit,
            normal_low=limit,
            unit=parsed_unit,
        )

    return ParsedThresholds(
        expected_range=joined[:80],
        nominal_value=0.0,
        unit=unit,
    )


def nominal_in_normal_zone(parsed: ParsedThresholds) -> float:
    """Retorna valor seguro dentro da faixa normal inferida."""
    if parsed.normal_low is not None and parsed.normal_high is not None:
        return (parsed.normal_low + parsed.normal_high) / 2.0
    if parsed.normal_high is not None:
        return max(parsed.normal_high * 0.85, 0.0)
    if parsed.normal_low is not None:
        return parsed.normal_low * 1.1
    if parsed.warning_limit is not None and parsed.critical_limit is not None:
        return max(parsed.warning_limit - 10.0, 0.0)
    if parsed.warning_limit is not None:
        if parsed.expected_range.startswith(">="):
            return parsed.warning_limit * 1.2
        return max(parsed.warning_limit * 0.6, 0.0)
    return parsed.nominal_value if parsed.nominal_value > 0 else 0.0


def compute_status(
    value: float,
    *,
    explicit_status: str | None = None,
    parsed: ParsedThresholds | None = None,
) -> str:
    if explicit_status in {"normal", "warning", "critical"}:
        return explicit_status

    if parsed is None:
        return "normal"

    if parsed.critical_limit is not None and value >= parsed.critical_limit:
        return "critical"
    if parsed.warning_limit is not None:
        below = (
            parsed.warn_below
            or parsed.expected_range.startswith(">=")
            or parsed.expected_range.startswith(">= ")
        )
        if below:
            if value < parsed.warning_limit:
                return "warning"
        elif value >= parsed.warning_limit:
            return "warning"
    return "normal"
