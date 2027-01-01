"""Credential-safe text for exception and dependency diagnostics."""
import re


_URL = re.compile(r"\b(?:https?|smb)://[^\s\"'<>]+", re.IGNORECASE)


def redacted_text(value):
    return _URL.sub("{redacted-url}", str(value))


def sanitize_exception(error):
    """Remove credentials from an exception and its chained transport causes."""
    seen = set()
    current = error
    while isinstance(current, BaseException) and id(current) not in seen:
        seen.add(id(current))
        current.args = tuple(
            redacted_text(argument) if isinstance(argument, str) else argument
            for argument in current.args
        )
        next_error = current.__cause__ or current.__context__
        current = next_error
    return error
