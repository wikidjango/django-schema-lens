"""Custom exceptions for django-schema-lens."""


class SchemaLensError(Exception):
    """Base exception for all django-schema-lens errors."""


class MigrationNotFoundError(SchemaLensError):
    """Raised when a requested migration file cannot be found."""


class AppNotFoundError(SchemaLensError):
    """Raised when a requested Django app cannot be found in the registry."""


class InvalidMigrationError(SchemaLensError):
    """Raised when a migration file cannot be parsed or is malformed."""


class RenderError(SchemaLensError):
    """Raised when rendering structured data to markdown fails."""
