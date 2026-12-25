def plain_name(value: str | None) -> str | None:
    """A name safe to use as a single file or folder name, or None (empty, hidden, or with path characters)."""
    value = (value or "").strip()
    bad = not value or value.startswith(".") or any(c in value for c in "/\\:")
    return None if bad else value
