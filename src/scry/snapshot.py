"""Save an endpoint inventory, then diff it against a later one.

The value of recon is mostly in the second run: what appeared between last
month's capture and this one is a shorter, more interesting list than the
whole surface, and it is the list a client can act on without re-reading
everything.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set

from .endpoints import Endpoint, normalize_url

__all__ = ["Diff", "Snapshot", "diff", "load_snapshot", "save_snapshot"]

FORMAT_VERSION = 1


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Snapshot:
    """A dated list of endpoints for one target."""

    target: str
    endpoints: List[str] = field(default_factory=list)
    params: Dict[str, List[str]] = field(default_factory=dict)
    created: str = field(default_factory=_now)
    tool: str = "scry"
    version: int = FORMAT_VERSION

    @classmethod
    def from_endpoints(
        cls,
        endpoints: Iterable[Endpoint],
        target: str,
        created: Optional[str] = None,
    ) -> "Snapshot":
        urls: List[str] = []
        params: Dict[str, List[str]] = {}
        for ep in endpoints:
            url = normalize_url(ep.url)
            if url in params:
                continue
            urls.append(url)
            params[url] = list(ep.params)
        return cls(
            target=target,
            endpoints=urls,
            params=params,
            created=created or _now(),
        )

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "tool": self.tool,
            "created": self.created,
            "target": self.target,
            "count": len(self.endpoints),
            "endpoints": self.endpoints,
            "params": self.params,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Snapshot":
        if not isinstance(data, dict):
            raise ValueError("snapshot must be a JSON object")
        version = data.get("version", FORMAT_VERSION)
        if version != FORMAT_VERSION:
            raise ValueError(f"unsupported snapshot version {version!r}")
        endpoints = data.get("endpoints") or []
        if not isinstance(endpoints, list):
            raise ValueError("snapshot 'endpoints' must be a list")
        params = data.get("params") or {}
        if not isinstance(params, dict):
            params = {}
        return cls(
            target=data.get("target", ""),
            endpoints=[str(u) for u in endpoints],
            params={str(k): list(v) for k, v in params.items()},
            created=data.get("created", ""),
            tool=data.get("tool", "scry"),
            version=version,
        )

    @property
    def param_names(self) -> Set[str]:
        return {name for names in self.params.values() for name in names}


@dataclass
class Diff:
    """What changed between two snapshots of the same target."""

    target: str
    before: str = ""
    after: str = ""
    added: List[str] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    unchanged: int = 0
    new_params: List[str] = field(default_factory=list)
    gone_params: List[str] = field(default_factory=list)

    @property
    def churn(self) -> float:
        """Fraction of the new surface that is new. 0.0 when nothing appeared."""
        total = len(self.added) + self.unchanged
        return round(len(self.added) / total, 3) if total else 0.0

    def to_dict(self) -> dict:
        return {
            "target": self.target,
            "before": self.before,
            "after": self.after,
            "added": self.added,
            "removed": self.removed,
            "unchanged": self.unchanged,
            "new_params": self.new_params,
            "gone_params": self.gone_params,
            "churn": self.churn,
        }

    def is_empty(self) -> bool:
        return not (self.added or self.removed or self.new_params or self.gone_params)


def diff(before: Snapshot, after: Snapshot) -> Diff:
    """Compare two snapshots. Endpoints are compared after normalisation."""
    old = {normalize_url(u) for u in before.endpoints}
    new = {normalize_url(u) for u in after.endpoints}
    added = sorted(new - old)
    removed = sorted(old - new)
    return Diff(
        target=after.target or before.target,
        before=before.created,
        after=after.created,
        added=added,
        removed=removed,
        unchanged=len(old & new),
        new_params=sorted(after.param_names - before.param_names),
        gone_params=sorted(before.param_names - after.param_names),
    )


def save_snapshot(snapshot: Snapshot, path: str | Path) -> Path:
    """Write a snapshot as pretty JSON so diffs of snapshots are readable too."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(snapshot.to_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def load_snapshot(path: str | Path) -> Snapshot:
    target = Path(path)
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read snapshot {target}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{target} is not valid JSON: {exc}") from exc
    return Snapshot.from_dict(data)
