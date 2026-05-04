"""ERD generation — extract model and relationship data for diagram rendering."""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.db import models as dj_models

from .utils import get_app_labels


ModelDict = dict[str, Any]
FieldDict = dict[str, Any]
RelationshipDict = dict[str, Any]
ErdData = dict[str, Any]


def _get_model_fields(model: type[dj_models.Model]) -> list[FieldDict]:
    """Extract field metadata from a Django model.

    ManyToManyFields are excluded because they represent junction tables, not
    columns on the model's own table.  They are captured separately as
    relationships by :func:`_get_relationships`.

    Args:
        model: A Django model class (not an instance).

    Returns:
        List of field info dicts, one per concrete field.
    """
    fields: list[FieldDict] = []
    for field in model._meta.get_fields():
        if not isinstance(field, dj_models.Field):
            continue
        if isinstance(field, dj_models.ManyToManyField):
            continue
        fields.append(
            {
                "name": field.name,
                "type": type(field).__name__,
                "primary_key": bool(field.primary_key),
                "null": bool(field.null),
                "blank": bool(getattr(field, "blank", False)),
                "unique": bool(field.unique),
            }
        )
    return fields


def _get_relationships(
    models_list: list[ModelDict],
    app_filter: str | None,
) -> list[RelationshipDict]:
    """Extract FK, M2M, and O2O relationships between models.

    Only relationships whose *source* model belongs to ``models_list`` are
    emitted.  Relationships that point to models outside the filtered set are
    still included (the ``to_app`` key records the foreign app) so callers can
    decide how to render external references.

    Self-referencing ForeignKeys are included without deduplication since both
    the "from" and "to" sides are the same model.

    Args:
        models_list: List of model dicts produced by :func:`get_erd_data`.
        app_filter: App label used for filtering, or ``None`` for all apps.

    Returns:
        List of relationship dicts.
    """
    relationships: list[RelationshipDict] = []
    seen: set[tuple[str, ...]] = set()

    for model_dict in models_list:
        app_label: str = model_dict["app"]
        model_name: str = model_dict["name"]

        try:
            model = apps.get_model(app_label, model_name)
        except LookupError:
            continue

        for field in model._meta.get_fields():
            if isinstance(field, dj_models.OneToOneField):
                to_model = field.related_model
                if to_model is None:
                    continue
                to_name: str = to_model._meta.object_name
                to_app: str = to_model._meta.app_label
                key: tuple[str, ...] = ("o2o", model_name, to_name, field.name)
                if key in seen:
                    continue
                seen.add(key)
                relationships.append(
                    {
                        "from_model": model_name,
                        "from_app": app_label,
                        "to_model": to_name,
                        "to_app": to_app,
                        "field_name": field.name,
                        "relation_type": "OneToOne",
                        "cardinality": "one_to_one",
                    }
                )

            elif isinstance(field, dj_models.ForeignKey):
                to_model = field.related_model
                if to_model is None:
                    continue
                to_name = to_model._meta.object_name
                to_app = to_model._meta.app_label
                key = ("fk", model_name, to_name, field.name)
                if key in seen:
                    continue
                seen.add(key)
                relationships.append(
                    {
                        "from_model": model_name,
                        "from_app": app_label,
                        "to_model": to_name,
                        "to_app": to_app,
                        "field_name": field.name,
                        "relation_type": "ForeignKey",
                        "cardinality": "many_to_one",
                    }
                )

            elif isinstance(field, dj_models.ManyToManyField):
                to_model = field.related_model
                if to_model is None:
                    continue
                to_name = to_model._meta.object_name
                to_app = to_model._meta.app_label
                # Canonical key prevents A->B and B->A duplicates for symmetrical M2M.
                canonical: tuple[str, ...] = tuple(sorted([model_name, to_name])) + (field.name,)
                if canonical in seen:
                    continue
                seen.add(canonical)
                relationships.append(
                    {
                        "from_model": model_name,
                        "from_app": app_label,
                        "to_model": to_name,
                        "to_app": to_app,
                        "field_name": field.name,
                        "relation_type": "ManyToMany",
                        "cardinality": "many_to_many",
                    }
                )

    return relationships


def get_erd_data(app_filter: str | None = None) -> ErdData:
    """Extract model and relationship data for ERD generation.

    Abstract models are excluded.  Proxy models are included and marked with
    ``proxy: True``.  Django internal apps (admin, contenttypes, sessions…)
    are included only when they fall within the requested ``app_filter``.

    Args:
        app_filter: If given, only include models from this app label.
            Raises :class:`~django_schema_lens.exceptions.AppNotFoundError`
            if the label is not installed.

    Returns:
        Dict with keys:

        - ``models`` — list of model dicts, each with ``name``, ``app``,
          ``proxy``, and ``fields``
        - ``relationships`` — list of relationship dicts
        - ``app_filter`` — the filter string that was used (or ``None``)
    """
    app_labels = get_app_labels(app_filter)
    models_list: list[ModelDict] = []

    for label in app_labels:
        app_config = apps.get_app_config(label)
        for model in app_config.get_models():
            meta = model._meta
            if meta.abstract:
                continue
            models_list.append(
                {
                    "name": meta.object_name,
                    "app": meta.app_label,
                    "proxy": bool(meta.proxy),
                    "fields": _get_model_fields(model),
                }
            )

    relationships = _get_relationships(models_list, app_filter)

    return {
        "models": models_list,
        "relationships": relationships,
        "app_filter": app_filter,
    }
