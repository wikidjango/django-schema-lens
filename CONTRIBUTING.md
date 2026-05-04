# Contributing to django-schema-lens

Thank you for your interest in contributing! This guide covers everything you need to get started.

---

## Design Principles

- **Zero runtime dependencies** — the package must only rely on the Python standard library and Django itself. Never add a third-party dependency.
- **Explicit errors** — raise specific exceptions from `exceptions.py` with human-readable messages. Never swallow errors silently.
- **Developer experience first** — CLI output should be readable by a human immediately, without post-processing.
- **Small surface area** — expose only what is needed. Prefer adding to existing modules over creating new abstractions.

---

## Setting Up Your Development Environment

```bash
# Clone the repo
git clone https://github.com/wikidjango/django-schema-lens.git
cd django-schema-lens

# Create and activate a virtual environment
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows
.venv\Scripts\activate

# Install the package in editable mode with dev extras
pip install -e ".[dev]"

# Or install dev tools manually
pip install pytest ruff mypy django
```

---

## Running the Tests

The test suite uses `pytest` and is self-contained — it configures Django settings inline.

```bash
pytest django_schema_lens/tests/test_all.py -v
```

To run tests with coverage:

```bash
pip install pytest-cov
pytest django_schema_lens/tests/test_all.py -v --cov=django_schema_lens --cov-report=term-missing
```

---

## Code Style

This project uses [Ruff](https://docs.astral.sh/ruff/) for linting and formatting.

```bash
# Check for issues
ruff check .

# Auto-fix issues
ruff check . --fix

# Format code
ruff format .
```

Configuration is in `pyproject.toml` under `[tool.ruff]`.

---

## Type Checking

All public functions and methods must have full type hints. Use [mypy](https://mypy.readthedocs.io/) for static analysis:

```bash
mypy django_schema_lens
```

Configuration is in `pyproject.toml` under `[tool.mypy]`.

---

## Pull Request Checklist

Before opening a PR, confirm the following:

- [ ] All existing tests pass (`pytest`)
- [ ] New behaviour is covered by tests
- [ ] No new runtime dependencies introduced
- [ ] All new public functions and classes have docstrings
- [ ] All new code has full type hints
- [ ] `ruff check .` reports no issues
- [ ] `mypy django_schema_lens` reports no errors
- [ ] `CHANGELOG.md` updated under `[Unreleased]`
- [ ] PR description explains the motivation and any trade-offs

---

## Reporting Issues

Please use the [GitHub issue tracker](https://github.com/wikidjango/django-schema-lens/issues) to report bugs or request features. Include:

- Your Django version
- Your Python version
- A minimal reproduction case

---

## License

By contributing to this project you agree that your contributions will be licensed under the [MIT License](LICENSE).
