"""K10+ vacuum and mop selection."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CMD_CHANGE_MODE, DEVICE_TYPE_K10, DEVICE_TYPE_K11, DOMAIN, PROP_CLEAN_MODE
from .coordinator import SwitchBotS10Coordinator
from .k10_api import botslab_region


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    if entry.data.get("device_type") == DEVICE_TYPE_K10 and botslab_region(
        coordinator.wonderlab_endpoint
        
    ):
        async_add_entities([SwitchBotCleaningMode(coordinator)])
    if entry.data.get("device_type") == DEVICE_TYPE_K11:
        async_add_entities([SwitchBotCleanTimes(coordinator)])


class SwitchBotCleaningMode(CoordinatorEntity[SwitchBotS10Coordinator], SelectEntity):
    """Select a cleaning mode without starting or stopping a task."""

    _attr_has_entity_name = True
    _attr_name = "Cleaning mode"
    _attr_icon = "mdi:robot-vacuum"

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_options = ["vacuum", "mop"]
        self._attr_unique_id = f"{coordinator.device_mac}_cleaning_mode"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.get("k10_controls_available", False)

    @property
    def current_option(self) -> str | None:
        mode = self.coordinator.data.get("clean_mode", {}).get("type")
        return {"sweep": "vacuum", "mop": "mop"}.get(mode)

    async def async_select_option(self, option: str) -> None:
        if option not in self._attr_options:
            raise HomeAssistantError("Select vacuum or mop")
        await self.coordinator.async_k10_control("mode", "sweep" if option == "vacuum" else "mop")
        
class SwitchBotCleanTimes(CoordinatorEntity[SwitchBotS10Coordinator], SelectEntity):
    """Number of cleaning passes (1x / 2x) for the K11+."""

    _attr_has_entity_name = True
    _attr_name = "Cleaning passes"
    _attr_icon = "mdi:repeat-variant"

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_options = ["1x", "2x"]
        self._attr_unique_id = f"{coordinator.device_mac}_clean_times"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_mac)}
        )
        self._optimistic_option: str | None = None

    def _option_from_data(self) -> str:
        times = (self.coordinator.data.get("clean_mode") or {}).get("times", 1)
        return "2x" if times == 2 else "1x"

    @property
    def current_option(self) -> str | None:
        if self._optimistic_option is not None:
            return self._optimistic_option
        return self._option_from_data()

    @callback
    def _handle_coordinator_update(self) -> None:
        if self._optimistic_option == self._option_from_data():
            self._optimistic_option = None
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        if option not in self._attr_options:
            raise HomeAssistantError(f"Invalid option: {option}")
        times = 2 if option == "2x" else 1
        current = await self.coordinator.async_get_properties([PROP_CLEAN_MODE])
        mode = dict(current.get(PROP_CLEAN_MODE) or {})
        params = {
            "fan_level": mode.get("fan_level", 2),
            "times": times,
            "type": mode.get("type", "sweep"),
            "water_level": mode.get("water_level", 1),
        }
        self._optimistic_option = option
        self.async_write_ha_state()
        await self.coordinator.async_send_command(CMD_CHANGE_MODE, {"0": params})
        await self.coordinator.async_request_refresh()
        if isinstance(self.coordinator.data, dict):
            cache = dict(self.coordinator.data.get("clean_mode") or {})
            cache["times"] = times
            self.coordinator.data["clean_mode"] = cache
