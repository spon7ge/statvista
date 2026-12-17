"""Write and read odds snapshots as Parquet without changing the JSON shape.

One column holds the document so nested props round-trip through ``json``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd


def snapshot_directory(env_key: str, default: str) -> str:
    """Directory for one snapshot kind. ``env_key`` wins when it is set."""
    value = os.environ.get(env_key, "").strip()
    if value:
        return os.path.expanduser(value)
    return default


def team_snapshot_path(props_path: str | Path) -> Path:
    """Team file for a props snapshot.

    ``data/props/{book}/{league}/props/..._props.parquet`` is written to
    ``data/props/{book}/{league}/team/..._team.parquet``. Any other props
    path keeps the team file in the same directory.
    """
    dest = parquet_path(props_path)
    name = dest.name
    if name.endswith("_props.parquet"):
        team_name = name[: -len("_props.parquet")] + "_team.parquet"
    else:
        team_name = f"{dest.stem}_team{dest.suffix or '.parquet'}"
    if dest.parent.name == "props":
        return dest.parent.parent / "team" / team_name
    return dest.with_name(team_name)


def parquet_path(path: str | Path) -> Path:
    """Return ``path`` with a ``.parquet`` suffix."""
    dest = Path(path)
    if dest.suffix.lower() == ".parquet":
        return dest
    return dest.with_suffix(".parquet")


def write_props_and_team(
    props_path: str | Path,
    props_payload: Any,
    team_payload: Any,
) -> tuple[Path, Path]:
    """Write props under ``.../props`` and team lines under the sibling ``team`` folder."""
    written_props = write_snapshot(props_path, props_payload)
    written_team = write_snapshot(team_snapshot_path(written_props), team_payload)
    return written_props, written_team


def write_snapshot(path: str | Path, payload: Any) -> Path:
    """Write ``payload`` to Parquet and return the path that was written."""
    dest = parquet_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame({"payload": [json.dumps(payload, ensure_ascii=False)]})
    frame.to_parquet(dest, index=False)
    return dest


def read_snapshot(path: str | Path) -> Any:
    """Load a snapshot written by :func:`write_snapshot`."""
    frame = pd.read_parquet(path)
    if frame.empty or "payload" not in frame.columns:
        raise ValueError(f"snapshot {path} has no payload")
    return json.loads(frame["payload"].iloc[0])
