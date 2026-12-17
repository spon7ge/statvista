"""Fresh installs must stay on SQLAlchemy 2.0.

SQLAlchemy 2.1 treats a bare postgresql:// URL as the psycopg 3 dialect.
Only psycopg2 is installed, so a new image fails on every engine call
unless the URL already starts with postgresql+psycopg2://.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIREMENT_FILES = (
    ROOT / "requirements.txt",
    ROOT / "backend" / "requirements.txt",
)


def _sqlalchemy_spec(path: Path) -> str:
    for line in path.read_text().splitlines():
        body = line.split("#", 1)[0].strip()
        if body.lower().startswith("sqlalchemy"):
            return body[len("sqlalchemy") :].replace(" ", "")
    raise AssertionError(f"{path} does not depend on sqlalchemy")


def test_sqlalchemy_requirement_excludes_2_1() -> None:
    for path in REQUIREMENT_FILES:
        spec = _sqlalchemy_spec(path)
        assert spec.startswith(">=2.0.51"), f"{path.name} dropped the 2.0.51 floor: {spec}"
        assert "<2.1" in spec, (
            f"{path.name} can resolve SQLAlchemy 2.1, which selects psycopg 3 "
            f"for postgresql:// ({spec})"
        )
