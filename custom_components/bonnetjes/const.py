"""Constants for the Bonnetjes integration."""

DOMAIN = "bonnetjes"
VERSION = "1.0.0"

CONF_PERSONS = "persons"

MEDIA_SUBDIR = "bonnetjes"
REIMBURSED_SUBDIR = "terugbetaald"

UPLOAD_URL = "/api/bonnetjes/upload"
STATIC_URL = "/bonnetjes_static"
CARD_FILE = "bonnetjes-card.js"

EVENT_UPLOADED = "bonnetjes_uploaded"
SIGNAL_CHANGED = "bonnetjes_changed"

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/heic": "heic",
    "image/heif": "heif",
    "application/pdf": "pdf",
}
TIMESTAMP_FORMAT = "%Y-%m-%d_%H%M%S"
