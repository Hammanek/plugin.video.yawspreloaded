"""Credential-safe text for exception and dependency diagnostics."""
import logging
import re
import weakref


_URL = re.compile(r"\b(?:https?|smb)://[^\s\"'<>]+", re.IGNORECASE)


def redacted_text(value, secrets=()):
    text = str(value)
    for secret in secrets:
        if isinstance(secret, str) and secret:
            text = text.replace(secret, "{redacted}")
    return _URL.sub("{redacted-url}", text)


class SecretValuesLogFilter(logging.Filter):
    def __init__(self):
        super().__init__()
        self._providers = weakref.WeakSet()

    def register(self, client):
        self._providers.add(client)

    def filter(self, record):
        secrets = [
            client._setting(name)
            for client in self._providers
            if client is not None
            for name in ("tmdb_api_key", "tmdb_access_token")
        ]
        record.msg = redacted_text(record.getMessage(), secrets)
        record.args = ()
        return True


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
