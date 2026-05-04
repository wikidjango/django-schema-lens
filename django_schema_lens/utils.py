"""Shared utilities for django-schema-lens."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from django.apps import apps

from .exceptions import AppNotFoundError, MigrationNotFoundError


def get_app_labels(app_filter: str | None = None) -> list[str]:
    """Return a sorted list of installed app labels, optionally filtered.

    Args:
        app_filter: If given, return only this single app label.

    Raises:
        AppNotFoundError: If app_filter is given but does not match any installed app.
    """
    all_labels = sorted(config.label for config in apps.get_app_configs())
    if app_filter is None:
        return all_labels
    if app_filter not in all_labels:
        raise AppNotFoundError(
            f"App '{app_filter}' is not installed. "
            f"Available apps: {', '.join(all_labels)}"
        )
    return [app_filter]


def get_migrations_dir(app_label: str) -> Path | None:
    """Return the migrations directory for an app, or None if it has no migrations.

    Args:
        app_label: Django app label.
    """
    try:
        app_config = apps.get_app_config(app_label)
    except LookupError:
        return None
    migrations_module_name = f"{app_config.name}.migrations"
    try:
        migrations_module = importlib.import_module(migrations_module_name)
    except ModuleNotFoundError:
        return None
    module_file = getattr(migrations_module, "__file__", None)
    if module_file is None:
        return None
    return Path(module_file).parent


def list_migration_files(app_label: str) -> list[Path]:
    """Return migration .py files for an app, sorted by migration number.

    Args:
        app_label: Django app label.
    """
    migrations_dir = get_migrations_dir(app_label)
    if migrations_dir is None:
        return []
    files = sorted(
        p for p in migrations_dir.glob("????_*.py") if p.name != "__init__.py"
    )
    return files


def parse_migration_number(filename: str) -> str:
    """Extract the migration number prefix (e.g. '0001') from a filename.

    Args:
        filename: Migration filename like '0001_initial.py'.
    """
    return filename.split("_")[0]


def load_migration_module(app_label: str, migration_name: str) -> Any:
    """Import and return a migration module by app label and migration name.

    Args:
        app_label: Django app label.
        migration_name: Migration name with or without .py extension.

    Raises:
        MigrationNotFoundError: If the migration cannot be imported.
    """
    name = migration_name.removesuffix(".py")
    try:
        app_config = apps.get_app_config(app_label)
    except LookupError as exc:
        raise MigrationNotFoundError(
            f"App '{app_label}' is not installed."
        ) from exc
    module_path = f"{app_config.name}.migrations.{name}"
    try:
        return importlib.import_module(module_path)
    except ModuleNotFoundError as exc:
        raise MigrationNotFoundError(
            f"Migration '{name}' not found in app '{app_label}'."
        ) from exc


def write_output(content: str, output_path: str | None) -> None:
    """Write content to a file or print to stdout.

    Args:
        content: Text content to write.
        output_path: File path to write to, or None to print to stdout.
    """
    if output_path is None:
        print(content)
        return
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def field_type_name(field: Any) -> str:
    """Return a human-readable name for a Django model field instance.

    Args:
        field: A Django model field instance.
    """
    return type(field).__name__
