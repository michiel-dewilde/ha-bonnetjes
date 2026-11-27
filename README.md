# Bonnetjes (receipts) for Home Assistant

Lets selected household members photograph a receipt from a dashboard and hand it in to
Home Assistant. Non-admin users can't upload media in Home Assistant itself; this
integration adds a small authenticated upload endpoint for exactly that.

- **Upload endpoint** `POST /api/bonnetjes/upload` (multipart field `file`; images or PDF, max 20 MB).
  Any logged-in user linked to one of the configured persons may upload; the file goes to
  `<local media>/bonnetjes/<first name>/<YYYY-MM-DD_HHMMSS>.<ext>` (on HA OS: `/media/bonnetjes/…`).
  The person is derived from the logged-in user, never from the request. Admins may add a
  field `persoon` to hand in a receipt for someone else.
- **Card** `custom:bonnetjes-card` (loaded automatically, no resource needed): buttons
  "Foto nemen" (opens the camera) and "Uit galerij". Photos are scaled down to 2000 px JPEG
  in the browser before upload. Options: `title`, `entity` (shows the open count),
  `persoon` (admins), `max_size`.
- **Event** `bonnetjes_uploaded` with `persoon`, `bestand`, `media_content_id`, `grootte`,
  `user_id`, for notifications.
- **Sensor** `sensor.bonnetjes_<first name>_open` per person: number of receipts not yet
  reimbursed, with `oudste`, `nieuwste` and `bestanden`.
- **Services** `bonnetjes.markeer_terugbetaald` (`persoon`, optional `tot`): move open receipts
  to the `terugbetaald` subfolder; `bonnetjes.verwijder` (`persoon`, `bestand`): delete one.
- Receipts are browsable under Media → My media → bonnetjes and are part of HA backups.

Install as a custom repository (category Integration), restart, add the integration and pick
the persons. Then add the card:

```yaml
type: custom:bonnetjes-card
entity: sensor.bonnetjes_simon_open
```
