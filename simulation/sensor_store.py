"""Estado runtime de leituras de sensores por processo."""

from __future__ import annotations

from simulation.models import (
    RuntimeSensorReading,
    SensorCatalogEntry,
    SensorDefault,
    SensorOverride,
    SimulationProfile,
    StepSensorContext,
)
from simulation.sensor_catalog import SensorCatalog
from simulation.threshold_parser import (
    compute_status,
    extract_unit_from_variable,
    nominal_in_normal_zone,
    parse_thresholds,
)
from tools.tool1_monitor_process.scenario_engine import StepSnapshot


class SensorStateStore:
    """Mantém leituras SCADA simuladas alinhadas ao passo IT corrente."""

    def __init__(self, catalog: SensorCatalog) -> None:
        self._catalog = catalog
        self._readings: dict[str, dict[str, RuntimeSensorReading]] = {}
        self._runtime_overrides: dict[str, dict[str, SensorOverride]] = {}
        self._resolved: dict[str, set[str]] = {}

    def _context_for_sensor(
        self,
        snapshot: StepSnapshot,
        sensor_id: str,
    ) -> StepSensorContext | None:
        return self._catalog.get_step_context(
            snapshot.process_id,
            snapshot.current_step_id,
            sensor_id,
        )

    def _thresholds_for(
        self,
        entry: SensorCatalogEntry,
        step_ctx: StepSensorContext | None,
    ) -> list[str]:
        if step_ctx and step_ctx.thresholds_text:
            return step_ctx.thresholds_text
        return entry.thresholds_text

    def _resolve_reading(
        self,
        sensor_id: str,
        *,
        process_id: str,
        entry: SensorCatalogEntry,
        step_ctx: StepSensorContext | None,
        profile: SimulationProfile,
        existing: RuntimeSensorReading | None,
        pds_default: SensorDefault | None,
    ) -> RuntimeSensorReading:
        thresholds = self._thresholds_for(entry, step_ctx)
        variable = (step_ctx.variable if step_ctx else "") or entry.variable
        parsed = parse_thresholds(
            thresholds_text=thresholds,
            variable=variable,
            fallback_unit=pds_default.unit if pds_default else "",
        )

        if sensor_id in self._resolved.get(process_id, set()):
            value = nominal_in_normal_zone(parsed)
            unit = (pds_default.unit if pds_default else parsed.unit) or extract_unit_from_variable(variable)
            sensor_name = (pds_default.sensor_name if pds_default else "") or variable or sensor_id
            expected_range = (pds_default.expected_range if pds_default else "") or parsed.expected_range
            return RuntimeSensorReading(
                sensor_id=sensor_id,
                sensor_name=sensor_name,
                value=value,
                unit=unit,
                expected_range=expected_range,
                status="normal",
            )

        override = profile.sensor_overrides.get(sensor_id)
        if override is not None:
            value = override.value if override.value is not None else nominal_in_normal_zone(parsed)
            expected_range = override.expected_range or pds_default.expected_range if pds_default else parsed.expected_range
            unit = override.unit or (pds_default.unit if pds_default else parsed.unit) or extract_unit_from_variable(variable)
            sensor_name = override.sensor_name or (pds_default.sensor_name if pds_default else variable or sensor_id)
            status = override.status or compute_status(value, parsed=parsed)
            return RuntimeSensorReading(
                sensor_id=sensor_id,
                sensor_name=sensor_name,
                value=value,
                unit=unit,
                expected_range=expected_range,
                status=status,
            )

        runtime_override = self._runtime_overrides.get(process_id, {}).get(sensor_id)
        if runtime_override is not None:
            value = (
                runtime_override.value
                if runtime_override.value is not None
                else (existing.value if existing else nominal_in_normal_zone(parsed))
            )
            expected_range = (
                runtime_override.expected_range
                or (existing.expected_range if existing else parsed.expected_range)
            )
            unit = (
                runtime_override.unit
                or (existing.unit if existing else parsed.unit)
                or extract_unit_from_variable(variable)
            )
            sensor_name = (
                runtime_override.sensor_name
                or (existing.sensor_name if existing else variable or sensor_id)
            )
            status = runtime_override.status or compute_status(value, parsed=parsed)
            return RuntimeSensorReading(
                sensor_id=sensor_id,
                sensor_name=sensor_name,
                value=value,
                unit=unit,
                expected_range=expected_range,
                status=status,
            )

        if existing is not None:
            # O valor nominal não vira warning só porque o texto do passo seguinte
            # parseia um limiar diferente. Desvio real entra por perfil ou override.
            if existing.status in {"normal", "warning", "critical"}:
                status = existing.status
            else:
                status = compute_status(existing.value, parsed=parsed)
            return RuntimeSensorReading(
                sensor_id=sensor_id,
                sensor_name=existing.sensor_name,
                value=existing.value,
                unit=existing.unit,
                expected_range=existing.expected_range,
                status=status,
            )

        if pds_default is not None:
            parsed = parse_thresholds(
                thresholds_text=[pds_default.expected_range],
                variable=variable,
                fallback_unit=pds_default.unit,
            )
            value = pds_default.value
            expected_range = pds_default.expected_range or parsed.expected_range
            unit = pds_default.unit or parsed.unit or extract_unit_from_variable(variable)
            sensor_name = pds_default.sensor_name or variable or sensor_id
            status = pds_default.status
        else:
            value = nominal_in_normal_zone(parsed)
            expected_range = parsed.expected_range
            unit = parsed.unit or extract_unit_from_variable(variable)
            sensor_name = variable or sensor_id
            status = compute_status(value, parsed=parsed)

        return RuntimeSensorReading(
            sensor_id=sensor_id,
            sensor_name=sensor_name,
            value=value,
            unit=unit,
            expected_range=expected_range,
            status=status,
        )

    def sync_process(
        self,
        snapshot: StepSnapshot,
        *,
        profile: SimulationProfile,
        exposed_sensors: list[dict[str, str]] | None = None,
    ) -> None:
        """Alinha leituras ao conjunto de sensores expostos."""
        process_id = snapshot.process_id
        sensor_specs = exposed_sensors if exposed_sensors is not None else snapshot.expected_sensors
        expected_ids = [sensor["id"] for sensor in sensor_specs if sensor.get("id")]

        process_readings = self._readings.setdefault(process_id, {})
        next_readings: dict[str, RuntimeSensorReading] = {}

        for sensor_id in expected_ids:
            entry = self._catalog.get(sensor_id)
            if entry is None:
                entry = SensorCatalogEntry(
                    sensor_id=sensor_id,
                    process_id=process_id,
                    variable=sensor_id,
                )
            step_ctx = self._context_for_sensor(snapshot, sensor_id)
            pds_default = entry.default
            next_readings[sensor_id] = self._resolve_reading(
                sensor_id,
                process_id=process_id,
                entry=entry,
                step_ctx=step_ctx,
                profile=profile,
                existing=process_readings.get(sensor_id),
                pds_default=pds_default,
            )

        self._readings[process_id] = next_readings

    def get_readings(self, process_id: str, expected_sensor_ids: list[str]) -> list[RuntimeSensorReading]:
        process_readings = self._readings.get(process_id, {})
        return [
            process_readings[sensor_id]
            for sensor_id in expected_sensor_ids
            if sensor_id in process_readings
        ]

    def resolve_sensor(self, process_id: str, sensor_id: str) -> None:
        """Ignora perfil e override: a leitura volta ao normal."""
        self._resolved.setdefault(process_id, set()).add(sensor_id)
        overrides = self._runtime_overrides.get(process_id)
        if overrides is not None:
            overrides.pop(sensor_id, None)

    def apply_runtime_override(
        self,
        process_id: str,
        sensor_id: str,
        override: SensorOverride,
    ) -> None:
        """Persiste override de alerta entre ticks (prioridade acima de PDS-surrogate)."""
        process_overrides = self._runtime_overrides.setdefault(process_id, {})
        process_overrides[sensor_id] = override

    def all_readings(self, process_id: str) -> list[RuntimeSensorReading]:
        return list(self._readings.get(process_id, {}).values())

    def get_reading(self, process_id: str, sensor_id: str) -> RuntimeSensorReading | None:
        return self._readings.get(process_id, {}).get(sensor_id)

    def clear(self) -> None:
        self._readings.clear()
        self._runtime_overrides.clear()
        self._resolved.clear()
