class HangWorkbenchError(Exception):
    """Base error for workbench operations."""


class ArtifactError(HangWorkbenchError):
    """Raised when hang artifacts cannot be parsed or are incomplete."""
