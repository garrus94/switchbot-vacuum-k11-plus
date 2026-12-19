"""Sensor entities for SwitchBot Vacuum rooms."""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONSUMABLE_LIFE_HOURS,
    DEVICE_TYPE_K10,
    DEVICE_TYPE_K10PRO,
    DEVICE_TYPE_K11,
    DOMAIN,
    ERROR_CODES,
    WORK_STATUS_FAULT,
)

from .coordinator import SwitchBotS10Coordinator

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class CleanSummaryDescription(SensorEntityDescription):
    """Description for clean summary sensor."""
    summary_key: str = ""
    scale: float = 1.0


CLEAN_SUMMARY_SENSORS: list[CleanSummaryDescription] = [
    CleanSummaryDescription(
        key="clean_area",
        summary_key="clean_area",
        name="Clean Area",
        native_unit_of_measurement="m²",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:floor-plan",
        scale=1.0,
    ),
    CleanSummaryDescription(
        key="total_area",
        summary_key="total_area",
        name="Total Area",
        native_unit_of_measurement="m²",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:floor-plan",
        scale=1.0,
    ),
    CleanSummaryDescription(
        key="clean_time",
        summary_key="clean_time_ms",
        name="Clean Time",
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        scale=0.001,
    ),
    CleanSummaryDescription(
        key="duration",
        summary_key="duration",
        name="Session Duration",
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        scale=0.001,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up room sensor entities."""
    coordinator: SwitchBotS10Coordinator = hass.data[DOMAIN][entry.entry_id]
    device_type = entry.data.get("device_type", "")

    entities: list[SensorEntity] = [
        SwitchBotVacuumError(coordinator),
        SwitchBotVacuumBattery(coordinator),
    ]

    if device_type not in (DEVICE_TYPE_K10, DEVICE_TYPE_K10PRO):
        entities.extend(
            SwitchBotCleanSummarySensor(coordinator, desc)
            for desc in CLEAN_SUMMARY_SENSORS
        )

    if device_type == DEVICE_TYPE_K10:
        entities += [SwitchBotMapRefreshSensor(coordinator), SwitchBotPathUpdateSensor(coordinator)]

    if device_type == DEVICE_TYPE_K11:
        entities.extend(
            SwitchBotConsumableSensor(coordinator, desc)
            for desc in CONSUMABLE_SENSORS
        )
        entities.append(SwitchBotCleanTypeSensor(coordinator))
        entities.append(SwitchBotDustCollectionSensor(coordinator))

    async_add_entities(entities)

    known_room_ids: set[str] = set()

    @callback
    def _async_add_new_rooms() -> None:
        """Add sensor entities for newly discovered rooms."""
        rooms = coordinator.data.get("rooms", {})
        new_entities = []
        for room_id, room_name in rooms.items():
            if room_id not in known_room_ids:
                known_room_ids.add(room_id)
                new_entities.append(
                    SwitchBotRoomSensor(
                        coordinator, room_id, room_name, on_remove=known_room_ids.discard
                    )
                )
        if new_entities:
            async_add_entities(new_entities)

    _async_add_new_rooms()
    # entry.async_on_unload(coordinator.async_add_listener(_async_add_new_rooms))


class SwitchBotK10TimestampSensor(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """A K10+ map diagnostic timestamp."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _key: str

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_{self._key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})


class SwitchBotMapRefreshSensor(SwitchBotK10TimestampSensor):
    """When Home Assistant last downloaded and rendered the K10+ map."""

    _key = "last_map_refresh"
    _attr_name = "Last map refresh"
    _attr_icon = "mdi:map-clock"

    @property
    def native_value(self):
        return self.coordinator.map_refreshed_at

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Explain a stale refresh with the last failure (fixed messages only)."""
        return {"last_error": self.coordinator.k10_last_error}


class SwitchBotPathUpdateSensor(SwitchBotK10TimestampSensor):
    """When new K10+ cleaning-path points last arrived."""

    _key = "last_path_update"
    _attr_name = "Last path update"
    _attr_icon = "mdi:map-marker-path"

    @property
    def native_value(self):
        return self.coordinator.path_updated_at

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Tell a failing track read apart from a path with nothing new."""
        return {"last_error": self.coordinator.k10_track_error}


class SwitchBotVacuumBattery(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Report battery through a sensor instead of the removed vacuum feature."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_has_entity_name = True
    _attr_name = "Battery"

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        """Initialize the battery sensor on the vacuum's device."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_battery"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})

    @property
    def native_value(self) -> int | None:
        """Return the last battery value reported by the coordinator."""
        return self.coordinator.data.get("battery")


class SwitchBotRoomSensor(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Sensor representing a room known to the vacuum.

    Hidden by default: rooms are exposed as vacuum segments for area cleaning,
    in the vacuum's ``rooms`` attribute and on the map. Enable a sensor to use
    its ``room_id`` attribute in templates.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        coordinator: SwitchBotS10Coordinator,
        room_id: str,
        room_name: str,
        on_remove: Callable[[str], None] | None = None,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._room_id = room_id
        self._on_remove = on_remove
        self._attr_unique_id = f"{coordinator.device_mac}_room_{room_id}"
        self._attr_name = room_name
        self._attr_icon = "mdi:floor-plan"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_mac)},
        )

    @property
    def native_value(self) -> str:
        """Return room name (updates if renamed in app)."""
        rooms = self.coordinator.data.get("rooms", {})
        return rooms.get(self._room_id, self._room_id)

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Return room ID as attribute."""
        return {"room_id": self._room_id}

    async def async_will_remove_from_hass(self) -> None:
        """Let the platform add this room's sensor again if the room comes back."""
        await super().async_will_remove_from_hass()
        if self._on_remove is not None:
            self._on_remove(self._room_id)


class SwitchBotCleanSummarySensor(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Sensor for S10 clean summary metrics."""

    entity_description: CleanSummaryDescription

    def __init__(
        self,
        coordinator: SwitchBotS10Coordinator,
        description: CleanSummaryDescription,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device_mac}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_mac)},
        )

    @property
    def native_value(self) -> float | None:
        """Return the sensor value."""
        summary = self.coordinator.data.get("clean_summary", {})
        if not isinstance(summary, dict):
            return None
        raw = summary.get(self.entity_description.summary_key)
        if raw is None:
            return None
        return round(raw * self.entity_description.scale, 1)


class SwitchBotVacuumError(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Sensor showing current error type as state for automations."""

    _attr_icon = "mdi:alert-circle-outline"

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_error"
        self._attr_name = "Error"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_mac)},
        )

    @property
    def native_value(self) -> str:
        """Return error type string for automation triggers."""
        error_code = self.coordinator.data.get("error_code", 0)
        work_status = self.coordinator.data.get("work_status", 0)
        if error_code == 0 and work_status == WORK_STATUS_FAULT:
            return "fault"
        return _resolve_error(error_code)

    @property
    def extra_state_attributes(self) -> dict[str, str | int]:
        """Return raw error code for advanced automations."""
        error_code = self.coordinator.data.get("error_code", 0)
        return {
            "error_code": error_code,
            "error_description": ERROR_CODES.get(
                error_code, f"Unknown error {error_code}"
            ),
            "work_status": self.coordinator.data.get("work_status", 0),
        }


def _resolve_error(error_code: int) -> str:
    """Map error code to string, logging unknown codes."""
    if error_code in ERROR_CODES:
        return ERROR_CODES[error_code]
    _LOGGER.warning(
        "Unknown SwitchBot vacuum error code %d — please report this",
        error_code,
    )
    return f"error_{error_code}"

@dataclass(frozen=True)
class ConsumableDescription(SensorEntityDescription):
    """Description for a consumable (filter / brush) remaining-life sensor."""
    consumable_type: str = ""   # key as the robot reports it in property 1048


CONSUMABLE_SENSORS: list[ConsumableDescription] = [
    ConsumableDescription(
        key="filter_life",
        consumable_type="dustStrainer",
        name="Dustbin Filter Life",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:air-filter",
    ),
    ConsumableDescription(
        key="side_brush_life",
        consumable_type="sideBrush",
        name="Side Brush Life",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:brush",
    ),
    ConsumableDescription(
        key="main_brush_life",
        consumable_type="rollBrush",
        name="Anti-Tangle Rubber Brush Life",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:broom",
    ),
]


class SwitchBotConsumableSensor(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Remaining life (%) of a filter or brush, derived from working time."""

    entity_description: ConsumableDescription

    def __init__(
        self,
        coordinator: SwitchBotS10Coordinator,
        description: ConsumableDescription,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device_mac}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_mac)},
        )

    def _working_time(self) -> int | None:
        """Find this part's working time (seconds) in the consumables list."""
        consumables = self.coordinator.data.get("consumables")
        if not isinstance(consumables, list):
            return None
        for item in consumables:
            if isinstance(item, dict) and item.get("type") == self.entity_description.consumable_type:
                wt = item.get("workingTime")
                return wt if isinstance(wt, int) else None
        return None

    @property
    def native_value(self) -> int | None:
        """Return remaining life as a percentage (0-100)."""
        working_time = self._working_time()
        if working_time is None or working_time < 0:
            return None
        life_hours = CONSUMABLE_LIFE_HOURS.get(self.entity_description.consumable_type)
        if not life_hours:
            return None
        remaining = 100 - working_time / (life_hours * 3600) * 100
        return max(0, min(100, round(remaining)))

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        """Expose the raw working time (seconds) for advanced automations."""
        return {"working_time_seconds": self._working_time()}
    
class SwitchBotCleanTypeSensor(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Current cleaning mode (sweep / mop)."""

    _attr_has_entity_name = True
    _attr_name = "Cleaning Mode"
    _attr_icon = "mdi:broom"

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_clean_type"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.get("clean_type")
        return value.capitalize() if isinstance(value, str) else None
        
class SwitchBotDustCollectionSensor(CoordinatorEntity[SwitchBotS10Coordinator], SensorEntity):
    """Total number of dust collections performed, with a breakdown by source."""

    _attr_has_entity_name = True
    _attr_name = "Dust Collection Count"
    _attr_icon = "mdi:delete-empty"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_dust_collection_count"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})

    def _attrs(self) -> dict:
        data = self.coordinator.data.get("dust_collection")
        if isinstance(data, dict) and isinstance(data.get("attributes"), dict):
            return data["attributes"]
        return {}

    @property
    def native_value(self) -> int | None:
        value = self._attrs().get("dust_collection_times")
        return value if isinstance(value, int) else None

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        attrs = self._attrs()
        return {
            k: v for k, v in attrs.items()
            if k != "dust_collection_times" and isinstance(v, int)
        }