"""Checksum-verified restore script for Aapka Gym backups.

Usage:
    python scripts/restore_db.py --backup backups/<file>.json.gz --database-url <target_url>
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import uuid
from datetime import date, datetime, time
from pathlib import Path

from sqlalchemy import Date, DateTime, Time, Uuid, create_engine, delete
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
import app.models  # noqa: E402, F401


def _verify_checksum(backup_path: Path, checksum_path: Path | None) -> None:
    sha_file = checksum_path or backup_path.with_suffix(backup_path.suffix + ".sha256")
    if not sha_file.exists():
        raise FileNotFoundError(f"Checksum file missing: {sha_file}")
    expected = sha_file.read_text(encoding="utf-8").strip().split()[0]
    actual = hashlib.sha256(backup_path.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch! Expected {expected}, got {actual}")


def _deserialize_row(table, row: dict) -> dict:
    out = {}
    for col in table.columns:
        val = row.get(col.name)
        if val is None:
            out[col.name] = None
        elif isinstance(col.type, Uuid) and isinstance(val, str):
            out[col.name] = uuid.UUID(val)
        elif isinstance(col.type, DateTime) and isinstance(val, str):
            out[col.name] = datetime.fromisoformat(val)
        elif isinstance(col.type, Date) and isinstance(val, str):
            out[col.name] = date.fromisoformat(val)
        elif isinstance(col.type, Time) and isinstance(val, str):
            out[col.name] = time.fromisoformat(val)
        else:
            out[col.name] = val
    return out


def restore_backup(backup_path: Path, database_url: str, checksum_path: Path | None = None) -> dict[str, int]:
    _verify_checksum(backup_path, checksum_path)

    with gzip.open(backup_path, "rb") as fh:
        payload = json.loads(fh.read().decode("utf-8"))

    tables_data: dict[str, list[dict]] = payload["tables"]
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {"prepare_threshold": None} if database_url.startswith("postgresql+psycopg") else {}
    engine = create_engine(database_url, connect_args=connect_args)
    Base.metadata.create_all(engine)

    restored_counts: dict[str, int] = {}
    with Session(engine) as db:
        # Delete in reverse FK dependency order, insert in forward FK dependency order
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))
        for table in Base.metadata.sorted_tables:
            raw_rows = tables_data.get(table.name, [])
            if raw_rows:
                deserialized = [_deserialize_row(table, r) for r in raw_rows]
                db.execute(table.insert(), deserialized)
            restored_counts[table.name] = len(raw_rows)
        db.commit()

    engine.dispose()
    return restored_counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore Aapka Gym database from backup")
    parser.add_argument("--backup", required=True, help="Path to .json.gz backup archive")
    parser.add_argument("--checksum", default=None, help="Optional path to .sha256 file")
    parser.add_argument("--database-url", default=None, help="Target SQLAlchemy DB URL")
    args = parser.parse_args()

    url = args.database_url or get_settings().database_url
    counts = restore_backup(Path(args.backup), url, Path(args.checksum) if args.checksum else None)
    print(f"Restore complete: {sum(counts.values())} rows restored across {len(counts)} tables")


if __name__ == "__main__":
    main()
