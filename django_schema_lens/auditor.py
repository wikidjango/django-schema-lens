"""Breaking change detector — scan migrations and flag dangerous operations."""

from __future__ import annotations

from typing import Any

from .utils import get_app_labels, list_migration_files, load_migration_module
from .exceptions import MigrationNotFoundError


Severity = str  # "ERROR" | "WARN"

AuditIssue = dict[str, Any]
AuditResult = dict[str, Any]

DJANGO_INTERNAL_APPS = {
    "admin",
    "auth",
    "contenttypes",
    "sessions",
    "messages",
    "staticfiles",
    "sites",
}


def _check_operation(op: Any, app_label: str, migration_name: str) -> AuditIssue | None:
    """Evaluate a single migration operation for dangerous patterns.

    Args:
        op: Django migration operation instance.
        app_label: App the migration belongs to.
        migration_name: Migration file name.

    Returns:
        An AuditIssue dict if the operation is flagged, otherwise None.
    """
    op_type = type(op).__name__

    if op_type == "RemoveField":
        return {
            "severity": "ERROR",
            "operation": op_type,
            "app": app_label,
            "migration": migration_name,
            "model": getattr(op, "model_name", "unknown"),
            "field": getattr(op, "name", "unknown"),
            "message": (
                f"RemoveField '{getattr(op, 'name', '?')}' on model "
                f"'{getattr(op, 'model_name', '?')}' — column will be dropped from the database."
            ),
        }

    if op_type == "DeleteModel":
        return {
            "severity": "ERROR",
            "operation": op_type,
            "app": app_label,
            "migration": migration_name,
            "model": getattr(op, "name", "unknown"),
            "field": None,
            "message": (
                f"DeleteModel '{getattr(op, 'name', '?')}' — entire table will be dropped."
            ),
        }

    if op_type == "AlterField":
        field = getattr(op, "field", None)
        null = getattr(field, "null", True) if field is not None else True
        if not null:
            return {
                "severity": "ERROR",
                "operation": op_type,
                "app": app_label,
                "migration": migration_name,
                "model": getattr(op, "model_name", "unknown"),
                "field": getattr(op, "name", "unknown"),
                "message": (
                    f"AlterField '{getattr(op, 'name', '?')}' on model "
                    f"'{getattr(op, 'model_name', '?')}' to a non-null field — "
                    "may fail if existing rows contain NULL values."
                ),
            }

    if op_type == "RenameField":
        return {
            "severity": "WARN",
            "operation": op_type,
            "app": app_label,
            "migration": migration_name,
            "model": getattr(op, "model_name", "unknown"),
            "field": f"{getattr(op, 'old_name', '?')} → {getattr(op, 'new_name', '?')}",
            "message": (
                f"RenameField on model '{getattr(op, 'model_name', '?')}': "
                f"'{getattr(op, 'old_name', '?')}' → '{getattr(op, 'new_name', '?')}' — "
                "any code referencing the old field name will break."
            ),
        }

    if op_type == "RenameModel":
        return {
            "severity": "WARN",
            "operation": op_type,
            "app": app_label,
            "migration": migration_name,
            "model": f"{getattr(op, 'old_name', '?')} → {getattr(op, 'new_name', '?')}",
            "field": None,
            "message": (
                f"RenameModel: '{getattr(op, 'old_name', '?')}' → "
                f"'{getattr(op, 'new_name', '?')}' — any FK references or "
                "raw SQL using the old table name will break."
            ),
        }

    if op_type == "AlterUniqueTogether":
        unique_together = list(getattr(op, "unique_together", None) or [])
        if not unique_together:
            return {
                "severity": "WARN",
                "operation": op_type,
                "app": app_label,
                "migration": migration_name,
                "model": getattr(op, "name", "unknown"),
                "field": None,
                "message": (
                    f"AlterUniqueTogether on '{getattr(op, 'name', '?')}' is removing "
                    "a unique constraint — duplicate rows may now be inserted."
                ),
            }

    if op_type == "RemoveIndex":
        index = getattr(op, "index", None)
        index_name = getattr(index, "name", None) if index is not None else getattr(op, "name", None)
        return {
            "severity": "WARN",
            "operation": op_type,
            "app": app_label,
            "migration": migration_name,
            "model": getattr(op, "model_name", "unknown"),
            "field": index_name,
            "message": (
                f"RemoveIndex '{index_name}' on model "
                f"'{getattr(op, 'model_name', '?')}' — queries relying on this index may slow down."
            ),
        }

    if op_type == "RemoveConstraint":
        constraint = getattr(op, "constraint", None)
        constraint_name = (
            getattr(constraint, "name", None) if constraint is not None else getattr(op, "name", None)
        )
        return {
            "severity": "WARN",
            "operation": op_type,
            "app": app_label,
            "migration": migration_name,
            "model": getattr(op, "model_name", "unknown"),
            "field": constraint_name,
            "message": (
                f"RemoveConstraint '{constraint_name}' on model "
                f"'{getattr(op, 'model_name', '?')}' — data integrity constraint removed."
            ),
        }

    return None


def audit_app(app_label: str) -> list[AuditIssue]:
    """Audit all migrations for a single app and return flagged issues.

    Args:
        app_label: Django app label.

    Returns:
        List of AuditIssue dicts ordered by migration, then operation.
    """
    files = list_migration_files(app_label)
    issues: list[AuditIssue] = []

    for migration_file in files:
        migration_name = migration_file.stem
        try:
            module = load_migration_module(app_label, migration_name)
        except MigrationNotFoundError:
            continue
        migration_class = getattr(module, "Migration", None)
        if migration_class is None:
            continue
        for op in getattr(migration_class, "operations", []):
            issue = _check_operation(op, app_label, migration_name)
            if issue is not None:
                issues.append(issue)

    return issues

DJANGO_INTERNAL_APPS = {
    "admin",
    "auth",
    "contenttypes",
    "sessions",
    "messages",
    "staticfiles",
    "sites",
}


def get_audit(app_filter: str | None = None) -> AuditResult:
    """Run breaking-change audit across all (or filtered) installed apps.

    Args:
        app_filter: If given, only audit this app label.

    Returns:
        Dict with keys: issues (list), error_count, warn_count, app_filter.
    """
    app_labels = get_app_labels(app_filter)

    # exclude Django internal apps unless explicitly filtered to one
    if app_filter is None:
        app_labels = [l for l in app_labels if l not in DJANGO_INTERNAL_APPS]

    all_issues: list[AuditIssue] = []

    for label in app_labels:
        all_issues.extend(audit_app(label))

    error_count = sum(1 for i in all_issues if i["severity"] == "ERROR")
    warn_count = sum(1 for i in all_issues if i["severity"] == "WARN")

    return {
        "issues": all_issues,
        "error_count": error_count,
        "warn_count": warn_count,
        "app_filter": app_filter,
    }
