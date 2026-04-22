"""Data provider exports."""

from .openbb_provider import OpenBBDataProvider, get_openbb_provider

__all__ = [
    "crypto_data",
    "OpenBBDataProvider",
    "get_openbb_provider",
]
