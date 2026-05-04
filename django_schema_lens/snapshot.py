"""Full schema snapshot — inspect all installed Django apps and their models."""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.db import models

from .utils import get_app_labels


FieldInfo = dict[str, Any]
ModelInfo = dict[str, Any]
AppInfo = dict[str, Any]
SnapshotData = list[AppInfo]


def _field_default(field: models.Field) -> str:
    """Return a human-readable representation of a field's default value.

    Args:
        field: A Django model field instance.
    """
    if field.default is models.fields.NOT_PROVIDED:
        return ""
    if callable(field.default):
        name = (
            getattr(field.default, "__name__", None)
            or getattr(type(field.default), "__name__", None)
            or repr(field.default)
        )
        return f"{name}()"
    return repr(field.default)


def _inspect_field(field: models.Field) -> FieldInfo:
    """Extract metadata from a single Django model field.

    Args:
        field: A Django model field instance.
    """
    return {
        "name": field.name,
        "type": type(field).__name__,
        "null": field.null,
        "blank": getattr(field, "blank", False),
        "default": _field_default(field),
        "unique": field.unique,
        "primary_key": field.primary_key,
        "db_column": field.column,
    }


def _inspect_model(model: type[models.Model]) -> ModelInfo:
    """Extract metadata from a single Django model class.

    Args:
        model: A Django model class (not an instance).
    """
    meta = model._meta
    fields: list[FieldInfo] = [_inspect_field(f) for f in meta.get_fields()
                                if isinstance(f, models.Field)]

    constraints: list[str] = [str(c) for c in getattr(meta, "constraints", [])]
    indexes: list[str] = [str(i) for i in getattr(meta, "indexes", [])]
    unique_together: list[tuple[str, ...]] = list(
        meta.unique_together if hasattr(meta, "unique_together") else []
    )
    index_together: list[tuple[str, ...]] = list(
        meta.index_together if hasattr(meta, "index_together") else []
    )

    return {
        "name": meta.object_name,
        "db_table": meta.db_table,
        "app": meta.app_label,
        "abstract": meta.abstract,
        "fields": fields,
        "constraints": constraints,
        "indexes": indexes,
        "unique_together": unique_together,
        "index_together": index_together,
    }


def get_snapshot(app_filter: str | None = None) -> SnapshotData:
    """Return a full schema snapshot for all (or filtered) installed apps.

    Each element in the returned list represents one Django app and contains
    its label, name, and a list of model metadata dicts.

    Args:
        app_filter: If given, only include this app label in the snapshot.

    Returns:
        List of app info dicts, each with keys: label, name, models.
    """
    app_labels = get_app_labels(app_filter)
    snapshot: SnapshotData = []

    for label in app_labels:
        app_config = apps.get_app_config(label)
        app_models = [
            _inspect_model(model)
            for model in app_config.get_models()
            if not model._meta.abstract
        ]
        if not app_models:
            continue
        snapshot.append(
            {
                "label": label,
                "name": app_config.name,
                "models": app_models,
            }
        )

    return snapshot
