"""Errors raised when creating CBZ archives."""


class CBZError(Exception):
    """Base exception for CBZ operations."""


class InvalidImageError(CBZError, ValueError):
    """Image content is empty, invalid or unsupported."""
