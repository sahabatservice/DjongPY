"""Zero-dependency internationalization (`DjongI18n`) with interpolation and locale detection."""

from __future__ import annotations

import re
from typing import Any

_VAR_RE = re.compile(r"\{(\w+)\}")


class DjongI18n:
    """Lightweight dictionary-based translator with `Accept-Language` resolution."""

    def __init__(self, default_locale: str = "en", messages: dict[str, dict[str, str]] | None = None) -> None:
        """Initializes the translator with a default locale and optional initial message catalogs."""
        self.default_locale = default_locale
        self.messages: dict[str, dict[str, str]] = {k: dict(v) for k, v in (messages or {}).items()}

    def add(self, locale: str, catalog: dict[str, str]) -> None:
        """Merges translation key-value pairs into the catalog for `locale`."""
        self.messages.setdefault(locale, {}).update(catalog)

    def resolve_locale(self, query_lang: str | None = None, accept_language: str | None = None) -> str:
        """Resolves the best available locale from `query_lang`, `accept_language`, or the default."""
        if query_lang and query_lang in self.messages:
            return query_lang
        if accept_language:
            for part in accept_language.split(","):
                code = part.split(";")[0].strip().lower()
                short = code.split("-")[0]
                if code in self.messages:
                    return code
                if short in self.messages:
                    return short
        return self.default_locale

    def t(self, key: str, locale: str | None = None, params: dict[str, Any] | None = None) -> str:
        """Translates `key` for `locale` with fallback to the default locale and optional `{var}` interpolation."""
        loc = locale or self.default_locale
        template = self.messages.get(loc, {}).get(key) or self.messages.get(self.default_locale, {}).get(key) or key
        if not params:
            return template
        return _VAR_RE.sub(lambda m: str(params.get(m.group(1), m.group(0))), template)
