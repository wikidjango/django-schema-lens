"""Migration history log — read and chronologically sort all migration metadata."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .exceptions import MigrationNotFoundError
from .utils import get_app_labels, list_migration_files, load_migration_module


MigrationEntry = dict[str, Any]
HistoryResult = list[MigrationEntry]


def _count_operations(migration_class: Any) -> int:
    """Return the number of operations in a migration class.

    Args:
        migration_class: The Migration class loaded from a migration module.
    """
    return len(getattr(migration_class, "operations", []))


def _extract_entry(
    app_label: str, migration_file: Path
) -> MigrationEntry | None:
    """Build a history entry dict for one migration file.

    Args:
        app_label: Django app label.
        migration_file: Path to the migration .py file.

    Returns:
        MigrationEntry dict or None if the migration cannot be loaded.
    """
    stem = migration_file.stem
    number_match = re.match(r"^(\d+)", stem)
    number = number_match.group(1) if number_match else "0000"

    try:
        module = load_migration_module(app_label, stem)
    except MigrationNotFoundError:
        return None

    migration_class = getattr(module, "Migration", None)
    if migration_class is None:
        return None

    dependencies: list[str] = [
        f"{dep[0]}.{dep[1]}" for dep in getattr(migration_class, "dependencies", [])
    ]
    operation_types: list[str] = [
        type(op).__name__ for op in getattr(migration_class, "operations", [])
    ]

    stat = migration_file.stat()
    mtime = stat.st_mtime

    return {
        "app": app_label,
        "name": stem,
        "number": number,
        "operation_count": _count_operations(migration_class),
        "operation_types": operation_types,
        "dependencies": dependencies,
        "mtime": mtime,
    }


def get_history(app_filter: str | None = None) -> HistoryResult:
    """Return a chronologically sorted history of all migrations.

    Entries are sorted first by migration number prefix, then alphabetically
    by app label for ties.

    Args:
        app_filter: If given, only include migrations from this app.

    Returns:
        List of MigrationEntry dicts sorted by (number, app, name).
    """
    app_labels = get_app_labels(app_filter)
    entries: list[MigrationEntry] = []

    for label in app_labels:
        for migration_file in list_migration_files(label):
            entry = _extract_entry(label, migration_file)
            if entry is not None:
                entries.append(entry)

    entries.sort(key=lambda e: (e["number"], e["app"], e["name"]))
    return entries
