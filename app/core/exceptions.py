"""Application-wide custom exceptions for Product Background Studio."""

class StudioError(Exception):
    """Base exception for all Studio errors."""

class ImageValidationError(StudioError):
    """Raised when an imported image fails integrity or format checks."""

class SegmentationError(StudioError):
    """Raised when foreground mask generation fails."""

class GenerationError(StudioError):
    """Raised when diffusion background generation fails."""

class CudaOOMError(GenerationError):
    """Raised when GPU runs out of VRAM during generation."""

class PreservationVerificationError(StudioError):
    """Raised when foreground RGB values at opaque pixels do not match original source."""

class DuplicateExhaustionError(StudioError):
    """Raised when maximum retry attempts for generating a unique background are exhausted."""

class DiskSpaceError(StudioError):
    """Raised when free disk space falls below safety margin."""

class ProjectNotFoundError(StudioError):
    """Raised when a requested project cannot be located on disk or in DB."""

