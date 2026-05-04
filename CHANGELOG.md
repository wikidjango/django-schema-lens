# Changelog

All notable changes to django-schema-lens will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- ERD generation via `schema_lens erd` subcommand
- Mermaid ERD format (default) — valid `erDiagram` block that renders on GitHub
- Interactive HTML ERD — self-contained single file, zero external dependencies
- Draggable cards, pan, zoom, relationship highlight, and field tooltip in HTML ERD
- `--format mermaid|html` flag on the `erd` subcommand
- `get_erd_data()` in `erd.py` — extracts models, fields, FK/O2O/M2M relationships
- `render_erd_mermaid()` and `render_erd_html()` in `renderer.py`
- Proxy models included in ERD output (marked with `· proxy` label)
- Abstract models excluded from ERD output

## [0.1.0] - 2026-05-01

### Added

- Migration diff between any two migrations (`schema_lens diff`)
- Full schema snapshot export to markdown (`schema_lens snapshot`)
- Model summary with all fields and types (`schema_lens models`)
- Breaking change detector with `ERROR` and `WARN` severity (`schema_lens audit`)
- Migration history log (`schema_lens history`)
- CLI command `manage.py schema_lens` with subcommands: `diff`, `snapshot`, `models`, `audit`, `history`
- `--output` flag on all subcommands to write to a file instead of stdout
- `--app` flag on all subcommands to filter by Django app label
- `--format` flag reserved for future format support (default: `markdown`)
- Zero runtime dependencies — only the Python standard library and Django itself
- Full type hints on all public functions and methods
- Docstrings on all public classes and functions
- Custom exceptions: `SchemaLensError`, `MigrationNotFoundError`, `AppNotFoundError`, `InvalidMigrationError`, `RenderError`
- Exit code `1` when `audit` detects `ERROR`-level issues

[Unreleased]: https://github.com/wikidjango/django-schema-lens/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/wikidjango/django-schema-lens/releases/tag/v0.1.0
