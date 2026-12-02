"""Render results for a terminal, a JSON file, or a report document.

Deliberately dependency-free: no colour, no box drawing beyond ASCII, and no
assumption that stdout is a terminal. Every renderer returns a string, so the
CLI decides where it goes and tests read it directly.
"""

from __future__ import annotations

import json
from typing import Iterable, List, Mapping, Sequence

__all__ = ["kv_block", "table", "to_json", "to_markdown_table"]


def kv_block(pairs: Sequence[tuple]) -> str:
    """Aligned ``key: value`` lines, for the header of a report."""
    if not pairs:
        return ""
    width = max(len(str(k)) for k, _ in pairs)
    return "\n".join(f"{str(k) + ':':<{width + 1}} {v}" for k, v in pairs)


def table(headers: Sequence[str], rows: Iterable[Sequence[object]], max_width: int = 100) -> str:
    """A plain ASCII table with no wrapping.

    Columns that would push the table past ``max_width`` are truncated with an
    ellipsis from the right, because a wrapped URL is worse than a clipped one:
    the interesting part is usually the path.
    """
    string_rows: List[List[str]] = [[str(cell) for cell in row] for row in rows]
    if not string_rows:
        return ""
    widths = [len(h) for h in headers]
    for row in string_rows:
        for i, cell in enumerate(row[: len(widths)]):
            widths[i] = max(widths[i], len(cell))

    overflow = sum(widths) + 2 * (len(widths) - 1) - max_width
    while overflow > 0:
        widest = widths.index(max(widths))
        if widths[widest] <= 8:
            break
        widths[widest] -= 1
        overflow -= 1

    def fmt(cells: Sequence[str]) -> str:
        out = []
        for i, cell in enumerate(cells):
            if len(cell) > widths[i]:
                cell = cell[: max(widths[i] - 1, 0)] + "…"
            out.append(cell.ljust(widths[i]))
        return "  ".join(out).rstrip()

    lines = [fmt(list(headers)), "  ".join("-" * w for w in widths)]
    lines.extend(fmt(row) for row in string_rows)
    return "\n".join(lines)


def to_json(payload: object, indent: int = 2) -> str:
    """Serialise results. ``sort_keys`` keeps diffable output stable."""
    return json.dumps(payload, indent=indent, sort_keys=True, ensure_ascii=False)


def to_markdown_table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    """A Markdown table for pasting into a ticket or a findings document."""
    header = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |" for row in rows]
    return "\n".join([header, rule] + body)
