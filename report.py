"""Compatibility entry point for source checkouts."""

from stellar_issuer_controls import (
    URL,
    analyze,
    compare,
    fetch,
    fetch_pages,
    main,
    natural,
    records,
)

__all__ = [
    "URL",
    "analyze",
    "compare",
    "fetch",
    "fetch_pages",
    "main",
    "natural",
    "records",
]
if __name__ == "__main__":
    raise SystemExit(main())
