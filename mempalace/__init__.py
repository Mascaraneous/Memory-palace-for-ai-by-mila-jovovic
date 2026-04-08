"""MemPalace — Give your AI a memory. No API key required."""

from .cli import main
from .version import __version__
from . import palace_db  # noqa: F401

__all__ = ["main", "__version__", "palace_db"]
