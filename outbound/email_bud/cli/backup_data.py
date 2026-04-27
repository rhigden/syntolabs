#!/usr/bin/env python3
"""
backup_data.py — Backup critical data files

Creates timestamped backups of leads.csv, crm_tasks.json, and other data files.
Keeps the last 7 daily backups.

Usage:
    python3 backup_data.py              # create backup
    python3 backup_data.py --restore    # list available backups
"""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-8s %(message)s")
log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
BACKUP_DIR = DATA_DIR / "backups"
MAX_BACKUPS = 7

FILES_TO_BACKUP = [
    "leads.csv",
    "crm_tasks.json",
    "suppression_list.json",
    "daily_sends.json",
]


def create_backup() -> str:
    """Create a timestamped backup. Returns backup directory path."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    backup_path = BACKUP_DIR / timestamp
    backup_path.mkdir(parents=True, exist_ok=True)

    backed_up = 0
    for filename in FILES_TO_BACKUP:
        src = DATA_DIR / filename
        if src.exists():
            shutil.copy2(str(src), str(backup_path / filename))
            backed_up += 1
            log.info(f"Backed up {filename}")
        else:
            log.info(f"Skipped {filename} (not found)")

    log.info(f"Backup complete: {backup_path} ({backed_up} files)")

    # Prune old backups
    if BACKUP_DIR.exists():
        backups = sorted([d for d in BACKUP_DIR.iterdir() if d.is_dir()])
        while len(backups) > MAX_BACKUPS:
            old = backups.pop(0)
            shutil.rmtree(old)
            log.info(f"Pruned old backup: {old.name}")

    return str(backup_path)


def list_backups() -> list[str]:
    """List available backups."""
    if not BACKUP_DIR.exists():
        return []
    return sorted([d.name for d in BACKUP_DIR.iterdir() if d.is_dir()])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--restore", action="store_true", help="List available backups")
    args = parser.parse_args()

    if args.restore:
        backups = list_backups()
        if backups:
            print(f"Available backups ({len(backups)}):")
            for b in backups:
                print(f"  {b}")
        else:
            print("No backups found.")
    else:
        create_backup()
