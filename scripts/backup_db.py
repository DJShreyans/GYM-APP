"""Portable, checksummed database backup script for Aapka Gym.

Works with PostgreSQL or SQLite via DATABASE_URL.
Usage:
    python scripts/backup_db.py --database-url <url> --out-dir backups
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

# Allow running from repo root
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
import app.models  # noqa: E402, F401


def _serialize_val(val):
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, (datetime, date, time)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


def create_backup(database_url: str, out_dir: Path) -> tuple[Path, Path, dict[str, int]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {"prepare_threshold": None} if database_url.startswith("postgresql+psycopg") else {}
    engine = create_engine(database_url, connect_args=connect_args)

    tables_data: dict[str, list[dict]] = {}
    counts: dict[str, int] = {}

    with Session(engine) as db:
        for table in Base.metadata.sorted_tables:
            rows = db.execute(select(table)).mappings().all()
            tables_data[table.name] = [
                {col: _serialize_val(val) for col, val in row.items()}
                for row in rows
            ]
            counts[table.name] = len(rows)

    engine.dispose()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = out_dir / f"aapka_gym_backup_{timestamp}.json.gz"
    checksum_path = backup_path.with_suffix(backup_path.suffix + ".sha256")

    payload = {
        "format_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tables": tables_data,
    }
    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    with gzip.open(backup_path, "wb") as fh:
        fh.write(raw_bytes)

    digest = hashlib.sha256(backup_path.read_bytes()).hexdigest()
    checksum_path.write_text(f"{digest}  {backup_path.name}\n", encoding="utf-8")
    return backup_path, checksum_path, counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup Aapka Gym database")
    parser.add_argument("--database-url", default=None, help="SQLAlchemy DB URL (defaults to DATABASE_URL setting)")
    parser.add_argument("--out-dir", default="backups", help="Output directory for backups")
    args = parser.parse_args()

    url = args.database_url or get_settings().database_url
    backup_path, checksum_path, counts = create_backup(url, Path(args.out_dir))
    total_rows = sum(counts.values())
    print(f"Backup written: {backup_path} ({total_rows} rows across {len(counts)} tables)")
    print(f"SHA-256 saved:  {checksum_path}")


if __name__ == "__main__":
    main()
