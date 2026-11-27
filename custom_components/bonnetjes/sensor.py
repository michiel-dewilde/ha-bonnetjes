"""One sensor per person: number of receipts not yet reimbursed."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import configured_persons, media_base, storage
from .const import DOMAIN, MEDIA_SUBDIR, SIGNAL_CHANGED

SCAN_INTERVAL = timedelta(minutes=10)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities(
        [OpenReceiptsSensor(entry, slug, entity_id) for slug, entity_id in configured_persons(hass).items()],
        update_before_add=True,
    )


class OpenReceiptsSensor(SensorEntity):
    _attr_has_entity_name = False
    _attr_icon = "mdi:receipt-text-outline"
    _attr_native_unit_of_measurement = "bonnetjes"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = True

    def __init__(self, entry: ConfigEntry, slug: str, person_entity_id: str) -> None:
        self._slug = slug
        self._person = person_entity_id
        self._attr_unique_id = f"{entry.entry_id}_{slug}_open"
        self._attr_name = f"Bonnetjes {slug.capitalize()} open"
        self.entity_id = f"sensor.bonnetjes_{slug}_open"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CHANGED, self._changed))

    async def _changed(self) -> None:
        await self.async_update()
        self.async_write_ha_state()

    async def async_update(self) -> None:
        names = await self.hass.async_add_executor_job(storage.list_open, media_base(self.hass), self._slug)
        self._attr_native_value = len(names)
        stamps = [storage.timestamp_of(n) for n in names]
        stamps = [s for s in stamps if s]
        tz = dt_util.get_default_time_zone()
        self._attr_extra_state_attributes = {
            "persoon": self._person,
            "map": f"media-source://media_source/local/{MEDIA_SUBDIR}/{self._slug}",
            "oudste": stamps[0].replace(tzinfo=tz).isoformat() if stamps else None,
            "nieuwste": stamps[-1].replace(tzinfo=tz).isoformat() if stamps else None,
            "bestanden": names[-50:],
        }
