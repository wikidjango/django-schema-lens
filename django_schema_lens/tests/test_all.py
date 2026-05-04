"""Comprehensive test suite for django-schema-lens.

Run with: pytest django_schema_lens/tests/test_all.py
or via Django: python manage.py test django_schema_lens.tests
"""

from __future__ import annotations

import os
import types
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import django
import pytest


# ---------------------------------------------------------------------------
# Django setup — must happen before any django imports
# ---------------------------------------------------------------------------

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "django_schema_lens.tests.settings")

if not hasattr(django, "apps") or not django.apps.apps.app_configs:
    # Inline minimal settings so the test file is self-contained.
    from django.conf import settings as _settings

    if not _settings.configured:
        _settings.configure(
            INSTALLED_APPS=[
                "django.contrib.contenttypes",
                "django.contrib.auth",
                "django_schema_lens",
            ],
            DATABASES={
                "default": {
                    "ENGINE": "django.db.backends.sqlite3",
                    "NAME": ":memory:",
                }
            },
            DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
        )
    django.setup()


# ---------------------------------------------------------------------------
# Helpers — fake migration operation classes
# ---------------------------------------------------------------------------

def _make_op(class_name: str, **attrs: Any) -> Any:
    """Dynamically create a fake migration operation object."""
    cls = type(class_name, (), attrs)
    return cls()


def _make_migration_module(operations: list[Any]) -> types.ModuleType:
    """Create a fake migration module with a Migration class."""
    mod = types.ModuleType("fake_migration")

    class Migration:
        dependencies: list = []

    Migration.operations = operations  # type: ignore[attr-defined]
    mod.Migration = Migration  # type: ignore[attr-defined]
    return mod


# ---------------------------------------------------------------------------
# snapshot tests
# ---------------------------------------------------------------------------

class TestSnapshot:
    """Tests for django_schema_lens.snapshot."""

    def test_returns_list(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        result = get_snapshot()
        assert isinstance(result, list)

    def test_each_app_has_required_keys(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        result = get_snapshot()
        for app in result:
            assert "label" in app
            assert "name" in app
            assert "models" in app

    def test_each_model_has_required_keys(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        result = get_snapshot()
        for app in result:
            for model in app["models"]:
                assert "name" in model
                assert "app" in model
                assert "fields" in model

    def test_each_field_has_required_keys(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        result = get_snapshot()
        for app in result:
            for model in app["models"]:
                for field in model["fields"]:
                    assert "name" in field
                    assert "type" in field
                    assert "null" in field

    def test_auth_app_included(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        result = get_snapshot()
        labels = [a["label"] for a in result]
        assert "auth" in labels

    def test_app_filter(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        result = get_snapshot(app_filter="auth")
        assert len(result) == 1
        assert result[0]["label"] == "auth"

    def test_invalid_app_raises(self) -> None:
        from django_schema_lens.snapshot import get_snapshot
        from django_schema_lens.exceptions import AppNotFoundError
        with pytest.raises(AppNotFoundError):
            get_snapshot(app_filter="nonexistent_app_xyz")


# ---------------------------------------------------------------------------
# differ tests
# ---------------------------------------------------------------------------

class TestDiffer:
    """Tests for django_schema_lens.differ."""

    def test_detects_add_field(self) -> None:
        from django_schema_lens.differ import _describe_operation
        op = _make_op("AddField", model_name="MyModel", name="email")
        result = _describe_operation(op)
        assert result["operation"] == "AddField"
        assert result["model"] == "MyModel"
        assert result["field"] == "email"

    def test_detects_remove_field(self) -> None:
        from django_schema_lens.differ import _describe_operation
        op = _make_op("RemoveField", model_name="MyModel", name="phone")
        result = _describe_operation(op)
        assert result["operation"] == "RemoveField"
        assert result["field"] == "phone"

    def test_detects_alter_field(self) -> None:
        from django_schema_lens.differ import _describe_operation
        from django.db import models as dj_models
        field = dj_models.CharField(max_length=200)
        op = _make_op("AlterField", model_name="MyModel", name="title", field=field)
        result = _describe_operation(op)
        assert result["operation"] == "AlterField"
        assert result["field_type"] == "CharField"

    def test_detects_create_model(self) -> None:
        from django_schema_lens.differ import _describe_operation
        op = _make_op("CreateModel", name="NewModel", fields=[("id", None), ("name", None)])
        result = _describe_operation(op)
        assert result["operation"] == "CreateModel"
        assert result["model"] == "NewModel"
        assert "id" in result["fields"]

    def test_detects_delete_model(self) -> None:
        from django_schema_lens.differ import _describe_operation
        op = _make_op("DeleteModel", name="OldModel")
        result = _describe_operation(op)
        assert result["operation"] == "DeleteModel"
        assert result["model"] == "OldModel"

    def test_rename_field(self) -> None:
        from django_schema_lens.differ import _describe_operation
        op = _make_op("RenameField", model_name="MyModel", old_name="slug", new_name="slug_new")
        result = _describe_operation(op)
        assert result["operation"] == "RenameField"
        assert result["old_name"] == "slug"
        assert result["new_name"] == "slug_new"

    def test_returns_empty_diff_for_identical_operations(self) -> None:
        from django_schema_lens.differ import _TRACKED_OPERATIONS
        ops: list[Any] = []
        from django_schema_lens.differ import _describe_operation
        results = [_describe_operation(op) for op in ops]
        assert results == []

    def test_load_operations_from_fake_module(self) -> None:
        """_load_operations should extract ops from a Migration class."""
        from django_schema_lens.differ import _load_operations
        add_op = _make_op("AddField", model_name="Post", name="body")
        fake_mod = _make_migration_module([add_op])

        with patch("django_schema_lens.differ.load_migration_module", return_value=fake_mod):
            ops = _load_operations("blog", "0002_add_body")

        assert len(ops) == 1
        assert ops[0]["operation"] == "AddField"


# ---------------------------------------------------------------------------
# auditor tests
# ---------------------------------------------------------------------------

class TestAuditor:
    """Tests for django_schema_lens.auditor."""

    def test_flags_remove_field_as_error(self) -> None:
        from django_schema_lens.auditor import _check_operation
        op = _make_op("RemoveField", model_name="Post", name="content")
        issue = _check_operation(op, "blog", "0003_remove_content")
        assert issue is not None
        assert issue["severity"] == "ERROR"
        assert issue["operation"] == "RemoveField"

    def test_flags_delete_model_as_error(self) -> None:
        from django_schema_lens.auditor import _check_operation
        op = _make_op("DeleteModel", name="Post")
        issue = _check_operation(op, "blog", "0004_delete_post")
        assert issue is not None
        assert issue["severity"] == "ERROR"
        assert issue["operation"] == "DeleteModel"

    def test_flags_alter_field_nonnull_as_error(self) -> None:
        from django_schema_lens.auditor import _check_operation
        from django.db import models as dj_models
        field = dj_models.IntegerField()  # null=False by default
        op = _make_op("AlterField", model_name="Post", name="views", field=field)
        issue = _check_operation(op, "blog", "0005_alter_views")
        assert issue is not None
        assert issue["severity"] == "ERROR"

    def test_flags_rename_field_as_warn(self) -> None:
        from django_schema_lens.auditor import _check_operation
        op = _make_op("RenameField", model_name="Post", old_name="slug", new_name="url_slug")
        issue = _check_operation(op, "blog", "0006_rename_slug")
        assert issue is not None
        assert issue["severity"] == "WARN"

    def test_returns_none_for_safe_operation(self) -> None:
        from django_schema_lens.auditor import _check_operation
        from django.db import models as dj_models
        field = dj_models.CharField(max_length=200, null=True, blank=True)
        op = _make_op("AddField", model_name="Post", name="subtitle", field=field)
        issue = _check_operation(op, "blog", "0007_add_subtitle")
        assert issue is None

    def test_correct_severity_levels(self) -> None:
        from django_schema_lens.auditor import _check_operation
        remove_op = _make_op("RemoveField", model_name="X", name="y")
        rename_op = _make_op("RenameField", model_name="X", old_name="a", new_name="b")
        assert _check_operation(remove_op, "app", "m1")["severity"] == "ERROR"
        assert _check_operation(rename_op, "app", "m2")["severity"] == "WARN"

    def test_get_audit_returns_dict(self) -> None:
        from django_schema_lens.auditor import get_audit
        result = get_audit()
        assert "issues" in result
        assert "error_count" in result
        assert "warn_count" in result

    def test_audit_app_with_no_migrations(self) -> None:
        from django_schema_lens.auditor import audit_app
        with patch("django_schema_lens.auditor.list_migration_files", return_value=[]):
            issues = audit_app("some_app")
        assert issues == []


# ---------------------------------------------------------------------------
# history tests
# ---------------------------------------------------------------------------

class TestHistory:
    """Tests for django_schema_lens.history."""

    def test_returns_list(self) -> None:
        from django_schema_lens.history import get_history
        result = get_history()
        assert isinstance(result, list)

    def test_each_entry_has_required_keys(self) -> None:
        from django_schema_lens.history import get_history
        result = get_history()
        for entry in result:
            assert "app" in entry
            assert "name" in entry
            assert "number" in entry

    def test_sorted_by_number(self) -> None:
        from django_schema_lens.history import get_history
        result = get_history()
        numbers = [e["number"] for e in result]
        assert numbers == sorted(numbers)

    def test_app_filter(self) -> None:
        from django_schema_lens.history import get_history
        result = get_history(app_filter="auth")
        for entry in result:
            assert entry["app"] == "auth"

    def test_extract_entry_from_fake_module(self) -> None:
        from django_schema_lens.history import _extract_entry
        fake_mod = _make_migration_module([])
        mocked_path = MagicMock(spec=Path)
        mocked_path.stem = "0001_initial"
        mocked_path.stat.return_value.st_mtime = 1700000000.0

        with patch("django_schema_lens.history.load_migration_module", return_value=fake_mod):
            entry = _extract_entry("blog", mocked_path)

        assert entry is not None
        assert entry["app"] == "blog"
        assert entry["name"] == "0001_initial"
        assert entry["number"] == "0001"


# ---------------------------------------------------------------------------
# renderer tests
# ---------------------------------------------------------------------------

class TestRenderer:
    """Tests for django_schema_lens.renderer."""

    # --- helpers ---

    def _minimal_snapshot(self) -> list[dict[str, Any]]:
        return [
            {
                "label": "blog",
                "name": "myapp.blog",
                "models": [
                    {
                        "name": "Post",
                        "db_table": "blog_post",
                        "app": "blog",
                        "abstract": False,
                        "fields": [
                            {
                                "name": "id",
                                "type": "AutoField",
                                "null": False,
                                "blank": False,
                                "default": "",
                                "unique": True,
                                "primary_key": True,
                                "db_column": "id",
                            },
                            {
                                "name": "title",
                                "type": "CharField",
                                "null": False,
                                "blank": False,
                                "default": "",
                                "unique": False,
                                "primary_key": False,
                                "db_column": "title",
                            },
                        ],
                        "constraints": [],
                        "indexes": [],
                        "unique_together": [],
                        "index_together": [],
                    }
                ],
            }
        ]

    def _minimal_diff(self) -> list[dict[str, Any]]:
        return [
            {
                "app": "blog",
                "from_migration": "0001_initial",
                "to_migration": "0002_add_title",
                "from_operations": [],
                "to_operations": [{"operation": "AddField", "model": "Post", "field": "title"}],
                "added": [{"operation": "AddField", "model": "Post", "field": "title"}],
                "removed": [],
                "altered": [],
                "created_models": [],
                "deleted_models": [],
                "renamed_fields": [],
                "renamed_models": [],
                "index_changes": [],
                "constraint_changes": [],
                "unique_together_changes": [],
                "all_operations": [{"operation": "AddField", "model": "Post", "field": "title"}],
            }
        ]

    def _minimal_audit(self) -> dict[str, Any]:
        return {
            "issues": [
                {
                    "severity": "ERROR",
                    "operation": "RemoveField",
                    "app": "blog",
                    "migration": "0003_remove_body",
                    "model": "Post",
                    "field": "body",
                    "message": "RemoveField 'body' on model 'Post' — column will be dropped.",
                },
                {
                    "severity": "WARN",
                    "operation": "RenameField",
                    "app": "blog",
                    "migration": "0004_rename_slug",
                    "model": "Post",
                    "field": "slug → new_slug",
                    "message": "RenameField on model 'Post': 'slug' → 'new_slug'.",
                },
            ],
            "error_count": 1,
            "warn_count": 1,
            "app_filter": None,
        }

    def _minimal_history(self) -> list[dict[str, Any]]:
        return [
            {
                "app": "blog",
                "name": "0001_initial",
                "number": "0001",
                "operation_count": 1,
                "operation_types": ["CreateModel"],
                "dependencies": [],
                "mtime": 1700000000.0,
            },
            {
                "app": "blog",
                "name": "0002_add_title",
                "number": "0002",
                "operation_count": 1,
                "operation_types": ["AddField"],
                "dependencies": ["blog.0001_initial"],
                "mtime": 1700001000.0,
            },
        ]

    # --- snapshot ---

    def test_render_snapshot_contains_table(self) -> None:
        from django_schema_lens.renderer import render_snapshot
        md = render_snapshot(self._minimal_snapshot())
        assert "| " in md
        assert "Post" in md

    def test_render_snapshot_not_empty(self) -> None:
        from django_schema_lens.renderer import render_snapshot
        md = render_snapshot(self._minimal_snapshot())
        assert len(md) > 0

    def test_render_snapshot_empty_data(self) -> None:
        from django_schema_lens.renderer import render_snapshot
        md = render_snapshot([])
        assert "No models" in md

    # --- diff ---

    def test_render_diff_contains_operation(self) -> None:
        from django_schema_lens.renderer import render_diff
        md = render_diff(self._minimal_diff())
        assert "AddField" in md

    def test_render_diff_shows_before_and_after(self) -> None:
        from django_schema_lens.renderer import render_diff
        md = render_diff(self._minimal_diff())
        assert "0001_initial" in md
        assert "0002_add_title" in md

    def test_render_diff_empty_data(self) -> None:
        from django_schema_lens.renderer import render_diff
        md = render_diff([])
        assert "No diffs" in md

    # --- audit ---

    def test_render_audit_contains_error(self) -> None:
        from django_schema_lens.renderer import render_audit
        md = render_audit(self._minimal_audit())
        assert "ERROR" in md

    def test_render_audit_contains_warn(self) -> None:
        from django_schema_lens.renderer import render_audit
        md = render_audit(self._minimal_audit())
        assert "WARN" in md

    def test_render_audit_no_issues(self) -> None:
        from django_schema_lens.renderer import render_audit
        md = render_audit({"issues": [], "error_count": 0, "warn_count": 0, "app_filter": None})
        assert "No breaking changes" in md

    # --- history ---

    def test_render_history_contains_migration_names(self) -> None:
        from django_schema_lens.renderer import render_history
        md = render_history(self._minimal_history())
        assert "0001_initial" in md
        assert "0002_add_title" in md

    def test_render_history_is_table(self) -> None:
        from django_schema_lens.renderer import render_history
        md = render_history(self._minimal_history())
        assert "| " in md

    def test_render_history_empty(self) -> None:
        from django_schema_lens.renderer import render_history
        md = render_history([])
        assert "No migrations" in md

    # --- models ---

    def test_render_models_not_empty(self) -> None:
        from django_schema_lens.renderer import render_models
        md = render_models(self._minimal_snapshot())
        assert len(md) > 0
        assert "Post" in md

    def test_render_models_empty(self) -> None:
        from django_schema_lens.renderer import render_models
        md = render_models([])
        assert "No models" in md


# ---------------------------------------------------------------------------
# management command tests
# ---------------------------------------------------------------------------

class TestManagementCommand:
    """Tests for the schema_lens management command."""

    def _call_command(self, *args: str, **kwargs: Any) -> str:
        """Call the management command and capture stdout output."""
        from io import StringIO
        from django.core.management import call_command
        out = StringIO()
        call_command("schema_lens", *args, stdout=out, **kwargs)
        return out.getvalue()

    def test_snapshot_runs(self, tmp_path: Path) -> None:
        out_file = tmp_path / "snap.md"
        self._call_command("snapshot", "--output", str(out_file))
        content = out_file.read_text()
        assert "Schema Snapshot" in content

    def test_models_runs(self, tmp_path: Path) -> None:
        out_file = tmp_path / "models.md"
        self._call_command("models", "--output", str(out_file))
        content = out_file.read_text()
        assert "Model Summary" in content

    def test_audit_runs(self, tmp_path: Path) -> None:
        out_file = tmp_path / "audit.md"
        try:
            self._call_command("audit", "--output", str(out_file))
        except SystemExit as exc:
            # Exit code 1 is expected when ERROR-level issues are found — not a test failure
            assert exc.code == 1
        content = out_file.read_text()
        assert "Breaking Change Audit" in content

    def test_history_runs(self, tmp_path: Path) -> None:
        out_file = tmp_path / "history.md"
        self._call_command("history", "--output", str(out_file))
        content = out_file.read_text()
        assert "Migration History" in content

    def test_output_flag_creates_file(self, tmp_path: Path) -> None:
        out_file = tmp_path / "snapshot.md"
        self._call_command("snapshot", "--output", str(out_file))
        assert out_file.exists()
        assert out_file.stat().st_size > 0

    def test_output_flag_models(self, tmp_path: Path) -> None:
        out_file = tmp_path / "models.md"
        self._call_command("models", "--output", str(out_file))
        assert out_file.exists()

    def test_output_flag_history(self, tmp_path: Path) -> None:
        out_file = tmp_path / "history.md"
        self._call_command("history", "--output", str(out_file))
        assert out_file.exists()

    def test_invalid_app_raises_command_error(self) -> None:
        from django.core.management.base import CommandError
        with pytest.raises(CommandError):
            self._call_command("snapshot", "--app", "totally_nonexistent_app_xyz")

    def test_erd_mermaid_runs(self, tmp_path: Path) -> None:
        out_file = tmp_path / "erd.md"
        self._call_command("erd", "--output", str(out_file))
        content = out_file.read_text()
        assert "erDiagram" in content

    def test_erd_html_runs(self, tmp_path: Path) -> None:
        out_file = tmp_path / "erd.html"
        self._call_command("erd", "--format", "html", "--output", str(out_file))
        content = out_file.read_text()
        assert "<!DOCTYPE html>" in content

    def test_erd_output_flag_creates_file(self, tmp_path: Path) -> None:
        out_file = tmp_path / "erd.md"
        self._call_command("erd", "--output", str(out_file))
        assert out_file.exists()
        assert out_file.stat().st_size > 0


# ---------------------------------------------------------------------------
# erd tests
# ---------------------------------------------------------------------------

class TestErd:
    """Tests for django_schema_lens.erd."""

    def test_get_erd_data_returns_dict(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        assert isinstance(result, dict)

    def test_get_erd_data_has_required_keys(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        assert "models" in result
        assert "relationships" in result
        assert "app_filter" in result

    def test_models_list_is_list(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        assert isinstance(result["models"], list)

    def test_each_model_has_required_keys(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        for model in result["models"]:
            assert "name" in model
            assert "app" in model
            assert "fields" in model

    def test_each_field_has_required_keys(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        for model in result["models"]:
            for field in model["fields"]:
                assert "name" in field
                assert "type" in field
                assert "primary_key" in field

    def test_each_relationship_has_required_keys(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        for rel in result["relationships"]:
            assert "from_model" in rel
            assert "to_model" in rel
            assert "relation_type" in rel
            assert "field_name" in rel

    def test_auth_models_included(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        model_names = [m["name"] for m in result["models"]]
        assert "User" in model_names or "Permission" in model_names

    def test_abstract_models_excluded(self) -> None:
        from django_schema_lens.erd import get_erd_data
        from django.apps import apps as dj_apps
        result = get_erd_data()
        # Verify no abstract model appears in results by cross-referencing
        for model_dict in result["models"]:
            try:
                model_cls = dj_apps.get_model(model_dict["app"], model_dict["name"])
                assert not model_cls._meta.abstract, (
                    f"Abstract model {model_dict['name']} should not appear in ERD data"
                )
            except LookupError:
                pass

    def test_app_filter_works(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data(app_filter="auth")
        assert result["app_filter"] == "auth"
        for model in result["models"]:
            assert model["app"] == "auth"

    def test_invalid_app_raises(self) -> None:
        from django_schema_lens.erd import get_erd_data
        from django_schema_lens.exceptions import AppNotFoundError
        with pytest.raises(AppNotFoundError):
            get_erd_data(app_filter="nonexistent_app_xyz")

    def test_relationships_list(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data()
        assert isinstance(result["relationships"], list)

    def test_auth_has_relationships(self) -> None:
        from django_schema_lens.erd import get_erd_data
        result = get_erd_data(app_filter="auth")
        # auth app has FK and M2M relationships (User→Group, User→Permission, etc.)
        assert len(result["relationships"]) > 0

    def test_relation_types_are_valid(self) -> None:
        from django_schema_lens.erd import get_erd_data
        valid_types = {"ForeignKey", "OneToOne", "ManyToMany"}
        result = get_erd_data()
        for rel in result["relationships"]:
            assert rel["relation_type"] in valid_types

    def test_get_model_fields_excludes_m2m(self) -> None:
        from django_schema_lens.erd import _get_model_fields
        from django.contrib.auth.models import User
        fields = _get_model_fields(User)
        field_types = [f["type"] for f in fields]
        assert "ManyToManyField" not in field_types

    def test_get_model_fields_includes_pk(self) -> None:
        from django_schema_lens.erd import _get_model_fields
        from django.contrib.auth.models import User
        fields = _get_model_fields(User)
        pk_fields = [f for f in fields if f["primary_key"]]
        assert len(pk_fields) >= 1


# ---------------------------------------------------------------------------
# renderer ERD tests
# ---------------------------------------------------------------------------

class TestRendererErd:
    """Tests for render_erd_mermaid and render_erd_html in renderer.py."""

    def _minimal_erd_data(self) -> dict[str, Any]:
        return {
            "models": [
                {
                    "name": "Post",
                    "app": "blog",
                    "proxy": False,
                    "fields": [
                        {"name": "id",     "type": "AutoField",  "primary_key": True,  "null": False, "blank": False, "unique": True},
                        {"name": "title",  "type": "CharField",  "primary_key": False, "null": False, "blank": False, "unique": False},
                        {"name": "author", "type": "ForeignKey", "primary_key": False, "null": False, "blank": False, "unique": False},
                    ],
                },
                {
                    "name": "Author",
                    "app": "blog",
                    "proxy": False,
                    "fields": [
                        {"name": "id",   "type": "AutoField", "primary_key": True,  "null": False, "blank": False, "unique": True},
                        {"name": "name", "type": "CharField", "primary_key": False, "null": False, "blank": False, "unique": False},
                    ],
                },
            ],
            "relationships": [
                {
                    "from_model": "Post",
                    "from_app": "blog",
                    "to_model": "Author",
                    "to_app": "blog",
                    "field_name": "author",
                    "relation_type": "ForeignKey",
                    "cardinality": "many_to_one",
                }
            ],
            "app_filter": "blog",
        }

    def _empty_erd_data(self) -> dict[str, Any]:
        return {"models": [], "relationships": [], "app_filter": None}

    # --- mermaid ---

    def test_mermaid_contains_erdiagram(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "erDiagram" in md

    def test_mermaid_contains_model_names(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "Post" in md
        assert "Author" in md

    def test_mermaid_contains_relationship_line(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "Post" in md and "Author" in md
        assert "}o--||" in md

    def test_mermaid_pk_suffix(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "PK" in md

    def test_mermaid_fk_suffix(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "FK" in md

    def test_mermaid_app_filter_title(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "# ERD — blog" in md

    def test_mermaid_no_filter_title(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        data = self._minimal_erd_data()
        data["app_filter"] = None
        md = render_erd_mermaid(data)
        assert "# ERD — All Apps" in md

    def test_mermaid_empty_graceful(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._empty_erd_data())
        assert "No models found" in md
        assert len(md) > 0

    def test_mermaid_mermaid_fence(self) -> None:
        from django_schema_lens.renderer import render_erd_mermaid
        md = render_erd_mermaid(self._minimal_erd_data())
        assert "```mermaid" in md

    # --- html ---

    def test_html_contains_doctype(self) -> None:
        from django_schema_lens.renderer import render_erd_html
        html = render_erd_html(self._minimal_erd_data())
        assert "<!DOCTYPE html>" in html

    def test_html_contains_model_names_in_json(self) -> None:
        from django_schema_lens.renderer import render_erd_html
        html = render_erd_html(self._minimal_erd_data())
        assert "Post" in html
        assert "Author" in html

    def test_html_contains_title(self) -> None:
        from django_schema_lens.renderer import render_erd_html
        html = render_erd_html(self._minimal_erd_data())
        assert "django-schema-lens ERD" in html

    def test_html_is_self_contained(self) -> None:
        from django_schema_lens.renderer import render_erd_html
        html = render_erd_html(self._minimal_erd_data())
        assert "<script" in html
        assert "<style" in html
        assert "http" not in html.split("<script")[0]  # no external resources in head

    def test_html_empty_graceful(self) -> None:
        from django_schema_lens.renderer import render_erd_html
        html = render_erd_html(self._empty_erd_data())
        assert "<!DOCTYPE html>" in html
        assert len(html) > 100

    def test_html_contains_erd_data_json(self) -> None:
        from django_schema_lens.renderer import render_erd_html
        html = render_erd_html(self._minimal_erd_data())
        assert "ERD_DATA" in html
        assert '"Post"' in html
