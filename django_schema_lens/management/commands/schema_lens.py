"""Management command: schema_lens — unified CLI for django-schema-lens."""

from __future__ import annotations

import sys
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from django_schema_lens.auditor import get_audit
from django_schema_lens.differ import get_diff, get_diff_all_apps
from django_schema_lens.erd import get_erd_data
from django_schema_lens.exceptions import AppNotFoundError, MigrationNotFoundError
from django_schema_lens.history import get_history
from django_schema_lens.renderer import (
    render_audit,
    render_diff,
    render_erd_html,
    render_erd_mermaid,
    render_history,
    render_models,
    render_snapshot,
)
from django_schema_lens.snapshot import get_snapshot
from django_schema_lens.utils import write_output


class Command(BaseCommand):
    """Inspect your Django database schema through migrations.

    Subcommands:
        diff      — compare two consecutive (or specified) migrations
        snapshot  — export the full schema to markdown
        models    — list all models and their fields
        audit     — detect breaking changes in migrations
        history   — show the migration history log
        erd       — generate an Entity Relationship Diagram
    """

    help = (
        "Inspect your Django database schema through migrations.\n"
        "Subcommands: diff, snapshot, models, audit, history, erd"
    )

    def add_arguments(self, parser: Any) -> None:
        """Register subcommands and shared flags."""
        subparsers = parser.add_subparsers(dest="subcommand", metavar="subcommand")
        subparsers.required = True

        # ---- diff ----
        diff_parser = subparsers.add_parser(
            "diff",
            help="Show diff between two migrations (defaults to last two).",
        )
        diff_parser.add_argument(
            "migrations",
            nargs="*",
            metavar="MIGRATION",
            help="Optional: two migration identifiers, e.g. 0002 0003",
        )
        _add_common_args(diff_parser)

        # ---- snapshot ----
        snap_parser = subparsers.add_parser(
            "snapshot",
            help="Export the full current schema to markdown.",
        )
        _add_common_args(snap_parser)

        # ---- models ----
        models_parser = subparsers.add_parser(
            "models",
            help="List all models and their fields.",
        )
        _add_common_args(models_parser)

        # ---- audit ----
        audit_parser = subparsers.add_parser(
            "audit",
            help="Detect breaking changes across all migrations.",
        )
        _add_common_args(audit_parser)

        # ---- history ----
        history_parser = subparsers.add_parser(
            "history",
            help="Show the migration history log.",
        )
        _add_common_args(history_parser)

        # ---- erd ----
        erd_parser = subparsers.add_parser(
            "erd",
            help="Generate an Entity Relationship Diagram.",
        )
        erd_parser.add_argument(
            "--output",
            metavar="FILE",
            help="Write output to FILE instead of printing to stdout.",
        )
        erd_parser.add_argument(
            "--app",
            metavar="APP",
            help="Filter output to a single Django app label.",
        )
        erd_parser.add_argument(
            "--format",
            default="mermaid",
            choices=["mermaid", "html"],
            help="Output format: mermaid (default) or html.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        """Dispatch to the appropriate subcommand handler."""
        subcommand = options["subcommand"]
        app_filter: str | None = options.get("app") or None
        output_path: str | None = options.get("output") or None

        try:
            if subcommand == "diff":
                self._handle_diff(options, app_filter, output_path)
            elif subcommand == "snapshot":
                self._handle_snapshot(app_filter, output_path)
            elif subcommand == "models":
                self._handle_models(app_filter, output_path)
            elif subcommand == "audit":
                self._handle_audit(app_filter, output_path)
            elif subcommand == "history":
                self._handle_history(app_filter, output_path)
            elif subcommand == "erd":
                self._handle_erd(options, app_filter, output_path)
            else:
                raise CommandError(f"Unknown subcommand: '{subcommand}'")
        except (AppNotFoundError, MigrationNotFoundError) as exc:
            raise CommandError(str(exc)) from exc

    def _handle_diff(
        self,
        options: dict[str, Any],
        app_filter: str | None,
        output_path: str | None,
    ) -> None:
        """Handle the diff subcommand."""
        migrations: list[str] = options.get("migrations") or []
        from_migration: str | None = None
        to_migration: str | None = None

        if len(migrations) == 2:
            from_migration, to_migration = migrations[0], migrations[1]
        elif len(migrations) == 1:
            raise CommandError(
                "Please provide either zero or two migration identifiers.\n"
                "Usage: schema_lens diff [FROM TO]"
            )
        elif len(migrations) > 2:
            raise CommandError(
                "Too many arguments. Provide at most two migration identifiers.\n"
                "Usage: schema_lens diff [FROM TO]"
            )

        if app_filter and (from_migration or to_migration):
            try:
                diff = get_diff(app_filter, from_migration, to_migration)
                results = [diff]
            except MigrationNotFoundError as exc:
                raise CommandError(str(exc)) from exc
        elif app_filter:
            results = get_diff_all_apps(app_filter)
        else:
            results = get_diff_all_apps(None, from_migration, to_migration)

        markdown = render_diff(results)
        write_output(markdown, output_path)
        if output_path:
            self.stdout.write(self.style.SUCCESS(f"Diff written to {output_path}"))

    def _handle_snapshot(self, app_filter: str | None, output_path: str | None) -> None:
        """Handle the snapshot subcommand."""
        data = get_snapshot(app_filter)
        markdown = render_snapshot(data)
        write_output(markdown, output_path)
        if output_path:
            self.stdout.write(self.style.SUCCESS(f"Snapshot written to {output_path}"))

    def _handle_models(self, app_filter: str | None, output_path: str | None) -> None:
        """Handle the models subcommand."""
        data = get_snapshot(app_filter)
        markdown = render_models(data)
        write_output(markdown, output_path)
        if output_path:
            self.stdout.write(self.style.SUCCESS(f"Model summary written to {output_path}"))

    def _handle_audit(self, app_filter: str | None, output_path: str | None) -> None:
        """Handle the audit subcommand."""
        result = get_audit(app_filter)
        markdown = render_audit(result)
        write_output(markdown, output_path)
        if output_path:
            self.stdout.write(self.style.SUCCESS(f"Audit written to {output_path}"))
        if result["error_count"] > 0:
            self.stderr.write(
                self.style.ERROR(
                    f"\n{result['error_count']} ERROR(s) detected — "
                    "review the audit report before running these migrations in production."
                )
            )
            sys.exit(1)

    def _handle_history(self, app_filter: str | None, output_path: str | None) -> None:
        """Handle the history subcommand."""
        data = get_history(app_filter)
        markdown = render_history(data)
        write_output(markdown, output_path)
        if output_path:
            self.stdout.write(self.style.SUCCESS(f"History written to {output_path}"))

    def _handle_erd(
        self,
        options: dict[str, Any],
        app_filter: str | None,
        output_path: str | None,
    ) -> None:
        """Handle the erd subcommand."""
        fmt: str = options.get("format") or "mermaid"
        data = get_erd_data(app_filter)

        if fmt == "html":
            content = render_erd_html(data)
            default_ext = ".html"
        else:
            content = render_erd_mermaid(data)
            default_ext = ".md"

        write_output(content, output_path)
        if output_path:
            self.stdout.write(
                self.style.SUCCESS(f"ERD ({fmt}) written to {output_path}")
            )
        elif not output_path and fmt == "html":
            self.stderr.write(
                self.style.WARNING(
                    "Tip: use --output erd.html to save the interactive HTML ERD to a file."
                )
            )


def _add_common_args(parser: Any) -> None:
    """Add --output, --app, and --format flags to a subcommand parser.

    Args:
        parser: argparse subparser to augment.
    """
    parser.add_argument(
        "--output",
        metavar="FILE",
        help="Write output to FILE instead of printing to stdout.",
    )
    parser.add_argument(
        "--app",
        metavar="APP",
        help="Filter output to a single Django app label.",
    )
    parser.add_argument(
        "--format",
        default="markdown",
        choices=["markdown"],
        help="Output format (default: markdown).",
    )
