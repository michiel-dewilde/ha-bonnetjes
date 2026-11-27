"""File handling for receipts (no Home Assistant imports, so it can be tested on its own)."""
from __future__ import annotations

import os
import re
import shutil
from datetime import datetime

from .const import REIMBURSED_SUBDIR, TIMESTAMP_FORMAT

_SAFE_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}(_\d+)?\.[a-z0-9]{2,5}$")


def slugify_first_name(name: str) -> str:
    """'Simon De Wilde' -> 'simon'. Only a-z, 0-9 and underscores survive."""
    first = (name or "").strip().split(" ")[0].lower()
    slug = re.sub(r"[^a-z0-9]+", "_", first).strip("_")
    return slug or "onbekend"


def person_dir(base: str, slug: str) -> str:
    return os.path.join(base, slug)


def new_file_path(base: str, slug: str, when: datetime, ext: str) -> str:
    """Path for a new receipt; adds _2, _3 ... if the second is already taken."""
    folder = person_dir(base, slug)
    os.makedirs(folder, exist_ok=True)
    stem = when.strftime(TIMESTAMP_FORMAT)
    path = os.path.join(folder, f"{stem}.{ext}")
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{stem}_{n}.{ext}")
        n += 1
    return path


def is_receipt_name(name: str) -> bool:
    return bool(_SAFE_NAME.match(name))


def timestamp_of(name: str) -> datetime | None:
    try:
        return datetime.strptime(name[:17], TIMESTAMP_FORMAT)
    except ValueError:
        return None


def list_open(base: str, slug: str) -> list[str]:
    """Receipt file names directly in the person's folder (not yet reimbursed), oldest first."""
    folder = person_dir(base, slug)
    if not os.path.isdir(folder):
        return []
    return sorted(n for n in os.listdir(folder)
                  if is_receipt_name(n) and os.path.isfile(os.path.join(folder, n)))


def mark_reimbursed(base: str, slug: str, until: datetime | None) -> list[str]:
    """Move open receipts with a timestamp <= until (all if None) to the reimbursed subfolder."""
    folder = person_dir(base, slug)
    target = os.path.join(folder, REIMBURSED_SUBDIR)
    moved = []
    for name in list_open(base, slug):
        ts = timestamp_of(name)
        if until is not None and (ts is None or ts > until):
            continue
        os.makedirs(target, exist_ok=True)
        shutil.move(os.path.join(folder, name), os.path.join(target, name))
        moved.append(name)
    return moved


def delete_receipt(base: str, slug: str, name: str) -> bool:
    """Delete one open or reimbursed receipt. Only exact receipt file names are accepted."""
    if not is_receipt_name(name):
        raise ValueError(f"Geen geldige bestandsnaam: {name}")
    for folder in (person_dir(base, slug), os.path.join(person_dir(base, slug), REIMBURSED_SUBDIR)):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            os.remove(path)
            return True
    return False
