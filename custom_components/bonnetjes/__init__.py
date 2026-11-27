"""Bonnetjes: let household members photograph receipts into Home Assistant's media folder."""
from __future__ import annotations

import logging
import os
from http import HTTPStatus

import voluptuous as vol
from aiohttp import web

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, Unauthorized
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from . import storage
from .const import (
    ALLOWED_TYPES,
    CARD_FILE,
    CONF_PERSONS,
    DOMAIN,
    EVENT_UPLOADED,
    MAX_UPLOAD_BYTES,
    MEDIA_SUBDIR,
    SIGNAL_CHANGED,
    STATIC_URL,
    UPLOAD_URL,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def media_base(hass: HomeAssistant) -> str:
    """<local media dir>/bonnetjes (on HA OS: /media/bonnetjes)."""
    local = hass.config.media_dirs.get("local") or hass.config.path("media")
    return os.path.join(local, MEDIA_SUBDIR)


def configured_persons(hass: HomeAssistant) -> dict[str, str]:
    """slug -> person entity_id for the persons selected in the config entry."""
    data = hass.data.get(DOMAIN, {})
    return dict(data.get("persons", {}))


def _compute_persons(hass: HomeAssistant, entity_ids: list[str]) -> dict[str, str]:
    persons = {}
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        name = state.name if state else entity_id.split(".", 1)[1].replace("_", " ")
        persons[storage.slugify_first_name(name)] = entity_id
    return persons


def _slug_for_user(hass: HomeAssistant, user_id: str) -> str | None:
    for slug, entity_id in configured_persons(hass).items():
        state = hass.states.get(entity_id)
        if state and state.attributes.get("user_id") == user_id:
            return slug
    return None


def _resolve_slug(hass: HomeAssistant, value: str) -> str:
    """Accept a slug ('simon') or a person entity_id ('person.simon_de_wilde')."""
    persons = configured_persons(hass)
    if value in persons:
        return value
    for slug, entity_id in persons.items():
        if entity_id == value:
            return slug
    raise HomeAssistantError(f"Onbekende persoon voor bonnetjes: {value}")


class BonnetjesUploadView(HomeAssistantView):
    """POST multipart 'file' (and, for admins only, 'persoon') to store a receipt."""

    url = UPLOAD_URL
    name = "api:bonnetjes:upload"
    requires_auth = True

    async def post(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        user = request["hass_user"]
        if DOMAIN not in hass.data:
            return self.json_message("Bonnetjes is niet ingesteld", HTTPStatus.SERVICE_UNAVAILABLE)

        reader = await request.multipart()
        slug = _slug_for_user(hass, user.id)
        payload = None
        content_type = None
        while (part := await reader.next()) is not None:
            if part.name == "persoon":
                wanted = (await part.text()).strip()
                if wanted:
                    if not user.is_admin:
                        raise Unauthorized()
                    try:
                        slug = _resolve_slug(hass, wanted)
                    except HomeAssistantError as err:
                        return self.json_message(str(err), HTTPStatus.BAD_REQUEST)
            elif part.name == "file":
                content_type = (part.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if content_type not in ALLOWED_TYPES:
                    return self.json_message(f"Bestandstype niet toegelaten: {content_type}", HTTPStatus.BAD_REQUEST)
                chunks, size = [], 0
                while chunk := await part.read_chunk(65536):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        return self.json_message("Bestand te groot", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                    chunks.append(chunk)
                payload = b"".join(chunks)

        if slug is None:
            return self.json_message("Deze gebruiker mag geen bonnetjes doorgeven", HTTPStatus.FORBIDDEN)
        if not payload:
            return self.json_message("Geen bestand ontvangen", HTTPStatus.BAD_REQUEST)

        now = dt_util.now()
        base = media_base(hass)

        def _write() -> str:
            path = storage.new_file_path(base, slug, now, ALLOWED_TYPES[content_type])
            with open(path, "wb") as fh:
                fh.write(payload)
            return path

        path = await hass.async_add_executor_job(_write)
        name = os.path.basename(path)
        _LOGGER.info("Bonnetje %s opgeslagen voor %s (%d bytes)", name, slug, len(payload))
        hass.bus.async_fire(EVENT_UPLOADED, {
            "persoon": slug,
            "person_entity_id": configured_persons(hass).get(slug),
            "bestand": name,
            "media_content_id": f"media-source://media_source/local/{MEDIA_SUBDIR}/{slug}/{name}",
            "grootte": len(payload),
            "user_id": user.id,
        }, context=self.context(request))
        async_dispatcher_send(hass, SIGNAL_CHANGED)
        return self.json({"ok": True, "persoon": slug, "bestand": name})


SERVICE_REIMBURSED_SCHEMA = vol.Schema({
    vol.Required("persoon"): cv.string,
    vol.Optional("tot"): cv.datetime,
})
SERVICE_DELETE_SCHEMA = vol.Schema({
    vol.Required("persoon"): cv.string,
    vol.Required("bestand"): cv.string,
})


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    data = hass.data.setdefault(DOMAIN, {})
    data["persons"] = _compute_persons(hass, entry.options.get(CONF_PERSONS, entry.data.get(CONF_PERSONS, [])))
    await hass.async_add_executor_job(os.makedirs, media_base(hass), 0o755, True)

    if not data.get("http_registered"):
        hass.http.register_view(BonnetjesUploadView())
        await hass.http.async_register_static_paths([
            StaticPathConfig(STATIC_URL, os.path.join(os.path.dirname(__file__), "www"), False)
        ])
        add_extra_js_url(hass, f"{STATIC_URL}/{CARD_FILE}?v={VERSION}")
        data["http_registered"] = True

    async def mark_reimbursed(call: ServiceCall) -> ServiceResponse:
        slug = _resolve_slug(hass, call.data["persoon"])
        until = call.data.get("tot")
        if until is not None:
            until = dt_util.as_local(until).replace(tzinfo=None) if until.tzinfo else until
        moved = await hass.async_add_executor_job(storage.mark_reimbursed, media_base(hass), slug, until)
        async_dispatcher_send(hass, SIGNAL_CHANGED)
        return {"verplaatst": moved}

    async def delete(call: ServiceCall) -> ServiceResponse:
        slug = _resolve_slug(hass, call.data["persoon"])
        try:
            ok = await hass.async_add_executor_job(storage.delete_receipt, media_base(hass), slug, call.data["bestand"])
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        async_dispatcher_send(hass, SIGNAL_CHANGED)
        return {"verwijderd": ok}

    hass.services.async_register(DOMAIN, "markeer_terugbetaald", mark_reimbursed,
                                 schema=SERVICE_REIMBURSED_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "verwijder", delete,
                                 schema=SERVICE_DELETE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload_on_update))
    return True


async def _reload_on_update(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.services.async_remove(DOMAIN, "markeer_terugbetaald")
        hass.services.async_remove(DOMAIN, "verwijder")
        hass.data[DOMAIN]["persons"] = {}
    return ok
