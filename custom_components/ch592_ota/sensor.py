"""Sensors exposing firmware version and OTA progress."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import Ch592OtaCoordinator
from .entity import build_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: Ch592OtaCoordinator = entry.runtime_data
    async_add_entities(
        [
            Ch592FirmwareVersionSensor(coordinator, entry),
            Ch592OtaStatusSensor(coordinator, entry),
            Ch592OtaProgressSensor(coordinator, entry),
            Ch592CurrentThresholdSensor(coordinator, entry),
            Ch592RawGasCounterSensor(coordinator, entry),
            Ch592GasTotalSensor(coordinator, entry),
            Ch592GasConsumptionSensor(coordinator, entry),
            Ch592GasCostSensor(coordinator, entry),
            Ch592CumulativeGasConsumptionSensor(coordinator, entry),
            Ch592DailyGasConsumptionSensor(coordinator, entry),
            Ch592DailyGasCostSensor(coordinator, entry),
            Ch592MonthlyGasConsumptionSensor(coordinator, entry),
            Ch592MonthlyGasCostSensor(coordinator, entry),
        ]
    )


class Ch592OtaEntity(SensorEntity):
    """Common base for entities backed by the coordinator."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, coordinator: Ch592OtaCoordinator, entry: ConfigEntry
    ) -> None:
        self.coordinator = coordinator
        self._entry = entry
        self._address = coordinator.address

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    @property
    def device_info(self):
        return build_device_info(self.coordinator)

    @property
    def available(self) -> bool:
        return True


class Ch592FirmwareVersionSensor(Ch592OtaEntity):
    """Firmware version reported in BTHome text object 0x53."""

    _attr_name = "固件版本"
    _attr_icon = "mdi:tag-text"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_firmware_version"

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.get("firmware_version")
        return str(value) if value else None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        last_seen = self.coordinator.last_seen
        return {
            "address": self._address,
            "ota_mode": self.coordinator.data.get("ota_mode"),
            "last_seen": last_seen.isoformat() if last_seen else None,
        }


class Ch592OtaStatusSensor(Ch592OtaEntity):
    """Current OTA state: idle, uploading, verifying, success, failed..."""

    _attr_name = "升级状态"
    _attr_icon = "mdi:update"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_ota_status"

    @property
    def native_value(self) -> str:
        return str(self.coordinator.data.get("status", "idle"))

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "phase": self.coordinator.data.get("phase"),
            "error": self.coordinator.data.get("error"),
            "wake_attempts": self.coordinator.data.get("wake_attempts"),
            "wake_error": self.coordinator.data.get("wake_error"),
            "ota_mode": self.coordinator.data.get("ota_mode"),
            # Supply voltage measured by the device in OTA mode (firmware >= 1.3.0).
            "vdd_mv": self.coordinator.data.get("vdd"),
            # Lowest value seen during the upload (fresh coin cell sags under load).
            "vdd_min_mv": self.coordinator.data.get("vdd_min"),
            "device_protocol": self.coordinator.data.get("protocol"),
            "device_features": (
                f"0x{int(self.coordinator.data['features']):02X}"
                if self.coordinator.data.get("features") is not None
                else None
            ),
            "mtu": self.coordinator.data.get("mtu"),
            "chunk": self.coordinator.data.get("chunk"),
            "verify_chunk": self.coordinator.data.get("verify_chunk"),
            "duration_s": self.coordinator.data.get("duration_s"),
            "gas_pending": self.coordinator.data.get("gas_pending"),
            "gas_result": self.coordinator.data.get("gas_result"),
            "device_threshold": self.coordinator.data.get("threshold"),
            "threshold_pending": self.coordinator.data.get("threshold_pending"),
            "threshold_result": self.coordinator.data.get("threshold_result"),
            "counting_paused": self.coordinator.data.get("counting_paused"),
            "counter_result": self.coordinator.data.get("counter_result"),
            "consumption_result": self.coordinator.data.get("consumption_result"),
        }


class Ch592OtaProgressSensor(Ch592OtaEntity):
    """Upload progress in percent."""

    _attr_name = "升级进度"
    _attr_icon = "mdi:progress-upload"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_ota_progress"

    @property
    def native_value(self) -> int:
        return int(self.coordinator.data.get("progress", 0))

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "uploaded": self.coordinator.data.get("uploaded"),
            "total": self.coordinator.data.get("total"),
        }


class Ch592CurrentThresholdSensor(Ch592OtaEntity):
    """Live threshold reported by normal advertisements after P/N changes."""

    _attr_name = "当前采样阈值（P/N按键调整）"
    _attr_icon = "mdi:tune-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_current_threshold"

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.get("threshold")
        return int(value) if value is not None else None


class Ch592GasSensor(Ch592OtaEntity):
    """Base for sensors whose values are stored in 0.001 m³ units."""

    _attr_device_class = SensorDeviceClass.GAS
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
    _attr_suggested_display_precision = 3
    _data_key: str

    def __init__(self, coordinator, entry, unique_name: str) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_{unique_name}"

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.get(self._data_key)
        return round(int(value) / 1000, 3) if value is not None else None


class Ch592RawGasCounterSensor(Ch592GasSensor):
    _attr_name = "设备原始计数"
    _attr_icon = "mdi:counter"
    _attr_state_class = SensorStateClass.TOTAL
    _data_key = "gas_value"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "raw_gas_counter")


class Ch592GasTotalSensor(Ch592GasSensor):
    """Manually entered mechanical meter reading.

    It only changes when the user writes a new reading through the number
    entity / set_gas service; device raw counter pulses never modify it.
    """

    _attr_name = "机械表实际读数"
    _attr_icon = "mdi:gas-cylinder"
    _attr_state_class = SensorStateClass.TOTAL
    _data_key = "gas_total"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "gas_total")

    @property
    def available(self) -> bool:
        return self.coordinator.data.get(self._data_key) is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        def m3(value):
            return round(int(value) / 1000, 3) if value is not None else None
        return {
            "raw_value_m3": m3(self.coordinator.data.get("gas_value")),
            "accepted_raw_value_m3": m3(self.coordinator.data.get("gas_accepted_raw")),
            "offset_m3": m3(self.coordinator.data.get("gas_offset")),
            "effective_offset_m3": m3(self.coordinator.data.get("gas_effective_offset")),
            "wrap_count": self.coordinator.data.get("gas_wraps"),
            "calibrated_at": self.coordinator.data.get("gas_calibrated_at"),
            "raw_reset_detected": self.coordinator.data.get("gas_reset_detected"),
            "manual": True,
        }


class Ch592GasConsumptionSensor(Ch592GasSensor):
    _attr_name = "累计用气量（统计）"
    _attr_icon = "mdi:chart-line"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _data_key = "gas_consumption_total"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "gas_consumption_total")


class Ch592GasCostSensor(Ch592OtaEntity):
    """Estimated gas cost from progressive tiered pricing."""

    _attr_name = "燃气费用估算"
    _attr_icon = "mdi:currency-cny"
    _attr_native_unit_of_measurement = "元"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_gas_cost"

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.get("gas_cost")
        return round(float(value), 2) if value is not None else None  # type: ignore[arg-type]

    @property
    def available(self) -> bool:
        return self.coordinator.data.get("gas_cost") is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        data = self.coordinator.data
        return {
            "tier": data.get("gas_tier"),
            "consumption_m3": (
                round(int(data["gas_consumption_total"]) / 1000, 3)
                if data.get("gas_consumption_total") is not None
                else None
            ),
            "tier1_limit_m3": data.get("gas_tier1_limit_m3"),
            "tier2_limit_m3": data.get("gas_tier2_limit_m3"),
            "price1": data.get("gas_price1"),
            "price2": data.get("gas_price2"),
            "price3": data.get("gas_price3"),
            "tier1_usage_m3": data.get("gas_tier1_usage_m3"),
            "tier2_usage_m3": data.get("gas_tier2_usage_m3"),
            "tier3_usage_m3": data.get("gas_tier3_usage_m3"),
            "tier1_cost": data.get("gas_tier1_cost"),
            "tier2_cost": data.get("gas_tier2_cost"),
            "tier3_cost": data.get("gas_tier3_cost"),
        }


class Ch592CumulativeGasConsumptionSensor(Ch592GasSensor):
    """Manual mechanical reading plus the current device raw counter."""

    _attr_name = "累计燃气消耗量"
    _attr_icon = "mdi:gas-cylinder"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _data_key = "gas_cumulative_consumption"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "cumulative_gas_consumption")

    @property
    def available(self) -> bool:
        return self.coordinator.data.get(self._data_key) is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        def m3(value):
            return round(int(value) / 1000, 3) if value is not None else None

        data = self.coordinator.data
        return {
            "manual_reading_m3": m3(data.get("gas_total")),
            "raw_counter_m3": m3(data.get("gas_value")),
        }


class Ch592DailyGasConsumptionSensor(Ch592GasSensor):
    """Gas volume consumed since local 00:00 today."""

    _attr_name = "今日燃气消耗量"
    _attr_icon = "mdi:calendar-today"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _data_key = "daily_consumption_total"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "daily_gas_consumption")


class Ch592MonthlyGasConsumptionSensor(Ch592GasSensor):
    """Gas volume consumed since the 1st of the current local month."""

    _attr_name = "本月燃气消耗量"
    _attr_icon = "mdi:calendar-month"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _data_key = "monthly_consumption_total"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "monthly_gas_consumption")


class Ch592PeriodCostSensor(Ch592OtaEntity):
    """Base for daily/monthly cost sensors in yuan."""

    _attr_icon = "mdi:currency-cny"
    _attr_native_unit_of_measurement = "元"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2
    _data_key: str

    def __init__(self, coordinator, entry, unique_name: str) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_{unique_name}"

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.get(self._data_key)
        return round(float(value), 2) if value is not None else None  # type: ignore[arg-type]

    @property
    def available(self) -> bool:
        return self.coordinator.data.get(self._data_key) is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "tier": self.coordinator.data.get("gas_tier"),
            "balance": self.coordinator.data.get("gas_balance"),
        }


class Ch592DailyGasCostSensor(Ch592PeriodCostSensor):
    _attr_name = "今日燃气费用"
    _data_key = "daily_cost"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "daily_gas_cost")


class Ch592MonthlyGasCostSensor(Ch592PeriodCostSensor):
    _attr_name = "本月燃气费用"
    _data_key = "monthly_cost"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "monthly_gas_cost")

