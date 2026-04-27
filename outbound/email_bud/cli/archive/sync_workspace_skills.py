#!/usr/bin/env python3

"""
sync_workspace_skills.py — Ensure .workspace/skills/ symlinks match .agent/skills/.

Run this after installing a new skill to keep both directories in sync.
Uses relative symlinks so the repo is portable across machines.
"""
from pathlib import Path
import os

import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _root = _Path(__file__).resolve().parent.parent.parent
    if str(_root) not in _sys.path:
        _sys.path.insert(0, str(_root))


OUTBOUND_ROOT = Path(__file__).resolve().parent.parent.parent
CLAUDE = OUTBOUND_ROOT / ".claude" / "skills"
WORKSPACE = OUTBOUND_ROOT / ".workspace" / "skills"

def sync():
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    workspace_targets = {p.name: p for p in WORKSPACE.iterdir() if p.is_symlink()}
    claude_skills = {p.name for p in CLAUDE.iterdir() if p.is_dir()}

    # Create missing symlinks (relative so repo is portable)
    for name in sorted(claude_skills):
        if name not in workspace_targets:
            target = os.path.relpath(CLAUDE / name, WORKSPACE)
            link = WORKSPACE / name
            link.symlink_to(target)
            print(f"Linked: {link.name} → {target}")

    # Remove orphaned symlinks (in workspace but not in claude)
    for name, link in workspace_targets.items():
        if name not in claude_skills:
            link.unlink()
            print(f"Removed orphan: {link.name}")

    count = len(list(WORKSPACE.iterdir()))
    print(f"\nSynced. .workspace/skills/ now has {count} symlinks.")

if __name__ == "__main__":
    sync()
