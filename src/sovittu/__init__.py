"""Sovittu: what we agreed, what we promised, and what happened next."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("sovittu")
except PackageNotFoundError:  # running from a source tree that was never installed
    __version__ = "0+unknown"
