"""Migration diff — compare operations between two migrations."""

from __future__ import annotations

from typing import Any

from .exceptions import MigrationNotFoundError
from .utils import (
    get_app_labels,
    list_migration_files,
    load_migration_module,
    parse_migration_number,
)


OperationDiff = dict[str, Any]
DiffResult = dict[str, Any]

_TRACKED_OPERATIONS = {
    "AddField",
    "RemoveField",
    "AlterField",
    "CreateModel",
    "DeleteModel",
    "RenameField",
    "RenameModel",
    "AddIndex",
    "RemoveIndex",
    "AddConstraint",
    "RemoveConstraint",
    "AlterUniqueTogether",
    "AlterIndexTogether",
}


def _describe_operation(op: Any) -> OperationDiff:
    """Convert a Django migration operation object into a serialisable dict.

    Args:
        op: A Django migration operation instance.
    """
    op_type = type(op).__name__
    info: OperationDiff = {"operation": op_type}

    if hasattr(op, "model_name"):
        info["model"] = op.model_name
    if hasattr(op, "name") and op_type not in ("CreateModel", "DeleteModel", "RenameModel"):
        info["field"] = getattr(op, "name", None)
    if op_type == "CreateModel":
        info["model"] = op.name
        info["fields"] = [f[0] for f in getattr(op, "fields", [])]
    if op_type == "DeleteModel":
        info["model"] = op.name
    if op_type == "RenameModel":
        info["old_name"] = op.old_name
        info["new_name"] = op.new_name
    if op_type == "RenameField":
        info["old_name"] = op.old_name
        info["new_name"] = op.new_name
    if op_type == "AlterField":
        field = getattr(op, "field", None)
        info["field_type"] = type(field).__name__ if field is not None else "unknown"
        info["null"] = getattr(field, "null", None) if field is not None else None
    if op_type in ("AddIndex", "RemoveIndex"):
        index = getattr(op, "index", None)
        info["index_name"] = getattr(index, "name", None) if index is not None else getattr(op, "name", None)
    if op_type in ("AddConstraint", "RemoveConstraint"):
        constraint = getattr(op, "constraint", None)
        info["constraint_name"] = (
            getattr(constraint, "name", None) if constraint is not None else getattr(op, "name", None)
        )
    if op_type in ("AlterUniqueTogether", "AlterIndexTogether"):
        info["unique_together"] = list(getattr(op, "unique_together", None) or [])
        info["index_together"] = list(getattr(op, "index_together", None) or [])

    return info


def _load_operations(app_label: str, migration_name: str) -> list[OperationDiff]:
    """Load operations from a migration file and return serialised descriptions.

    Args:
        app_label: Django app label.
        migration_name: Migration name (e.g. '0001_initial').
    """
    module = load_migration_module(app_label, migration_name)
    migration_class = getattr(module, "Migration", None)
    if migration_class is None:
        raise MigrationNotFoundError(
            f"No Migration class found in '{migration_name}' for app '{app_label}'."
        )
    operations = getattr(migration_class, "operations", [])
    return [_describe_operation(op) for op in operations
            if type(op).__name__ in _TRACKED_OPERATIONS]


def _resolve_migration_name(app_label: str, identifier: str) -> str:
    """Resolve a partial migration identifier (number or full name) to a full name.

    Args:
        app_label: Django app label.
        identifier: Migration number like '0002' or full name like '0002_add_field'.

    Raises:
        MigrationNotFoundError: If no matching migration is found.
    """
    files = list_migration_files(app_label)
    for f in files:
        stem = f.stem
        if stem == identifier or parse_migration_number(stem) == identifier:
            return stem
    raise MigrationNotFoundError(
        f"Migration '{identifier}' not found in app '{app_label}'."
    )


def get_diff(
    app_label: str,
    from_migration: str | None = None,
    to_migration: str | None = None,
) -> DiffResult:
    """Compare operations between two migrations for a given app.

    When no migrations are specified, compares the last two migrations
    in the app's migration directory.

    Args:
        app_label: Django app label.
        from_migration: Starting migration identifier (number or full name).
        to_migration: Ending migration identifier (number or full name).

    Returns:
        Dict with keys: app, from_migration, to_migration, added, removed,
        altered, created_models, deleted_models, renamed_fields, renamed_models,
        index_changes, constraint_changes, unique_together_changes, all_operations.

    Raises:
        MigrationNotFoundError: If migrations cannot be resolved.
    """
    files = list_migration_files(app_label)
    if len(files) < 1:
        raise MigrationNotFoundError(f"App '{app_label}' has no migrations.")

    if from_migration is None and to_migration is None:
        if len(files) < 2:
            raise MigrationNotFoundError(
                f"App '{app_label}' has fewer than 2 migrations; cannot auto-diff."
            )
        from_name = files[-2].stem
        to_name = files[-1].stem
    else:
        if from_migration is None or to_migration is None:
            raise MigrationNotFoundError(
                "Both from_migration and to_migration must be provided together."
            )
        from_name = _resolve_migration_name(app_label, from_migration)
        to_name = _resolve_migration_name(app_label, to_migration)

    from_ops = _load_operations(app_label, from_name)
    to_ops = _load_operations(app_label, to_name)

    def ops_of_type(ops: list[OperationDiff], *types: str) -> list[OperationDiff]:
        return [o for o in ops if o["operation"] in types]

    return {
        "app": app_label,
        "from_migration": from_name,
        "to_migration": to_name,
        "from_operations": from_ops,
        "to_operations": to_ops,
        "added": ops_of_type(to_ops, "AddField"),
        "removed": ops_of_type(to_ops, "RemoveField"),
        "altered": ops_of_type(to_ops, "AlterField"),
        "created_models": ops_of_type(to_ops, "CreateModel"),
        "deleted_models": ops_of_type(to_ops, "DeleteModel"),
        "renamed_fields": ops_of_type(to_ops, "RenameField"),
        "renamed_models": ops_of_type(to_ops, "RenameModel"),
        "index_changes": ops_of_type(to_ops, "AddIndex", "RemoveIndex"),
        "constraint_changes": ops_of_type(to_ops, "AddConstraint", "RemoveConstraint"),
        "unique_together_changes": ops_of_type(
            to_ops, "AlterUniqueTogether", "AlterIndexTogether"
        ),
        "all_operations": to_ops,
    }


def get_diff_all_apps(
    app_filter: str | None = None,
    from_migration: str | None = None,
    to_migration: str | None = None,
) -> list[DiffResult]:
    """Run migration diff across all (or filtered) apps.

    Args:
        app_filter: If given, only diff this app.
        from_migration: Starting migration identifier.
        to_migration: Ending migration identifier.

    Returns:
        List of DiffResult dicts, one per app that has at least 2 migrations.
    """
    results: list[DiffResult] = []
    for label in get_app_labels(app_filter):
        files = list_migration_files(label)
        if len(files) < 2:
            continue
        try:
            results.append(get_diff(label, from_migration, to_migration))
        except MigrationNotFoundError:
            continue
    return results
