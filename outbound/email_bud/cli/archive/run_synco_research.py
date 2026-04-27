#!/usr/bin/env python3
"""
run_synco_research.py — Orchestrate synco research pipeline.

Combines web research (via research-scraper) + book extraction + synthesis
into one pipeline. All output goes to synco/research/.

Usage:
    python3 email_bud/cli/run_synco_research.py                    # Run full pipeline
    python3 email_bud/cli/run_synco_research.py --web-only        # Skip book extraction
    python3 email_bud/cli/run_synco_research.py --books-only       # Skip web research
    python3 email_bud/cli/run_synco_research.py --topic "AI agents for agencies"
                                                          # Research a specific topic
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Paths
REPO = Path(__file__).parent.parent.parent
SYNCO = REPO / "synco"
BOOKS = SYNCO / "books"
RESEARCH = SYNCO / "research"
EXTRACTED = RESEARCH / "extracted"
CONTEXT = REPO / "ops" / "context"


def log(msg: str):
    print(f"[synco-pipeline] {msg}")


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(REPO),
        capture_output=True,
        text=True,
    )


def step_print(label: str):
    print(f"\n{'='*50}")
    print(f"  {label}")
    print(f"{'='*50}")


def extract_books():
    """Extract text from any new books in synco/books/."""
    step_print("STEP 1: Extract Books")
    pdfs = list(BOOKS.glob("*.pdf"))
    epubs = list(BOOKS.glob("*.epub"))

    if not pdfs and not epubs:
        log("No books found in synco/books/")
        return

    if pdfs:
        log(f"Found {len(pdfs)} PDF(s)")
        r = run(["email_bud/cli/extract_pdf.py"])
        if r.returncode != 0:
            log(f"PDF extraction warning: {r.stderr.strip()}")
        else:
            log(r.stdout.strip())

    if epubs:
        log(f"Found {len(epubs)} EPUB(s)")
        r = run(["email_bud/cli/extract_epub.py"])
        if r.returncode != 0:
            log(f"EPUB extraction warning: {r.stderr.strip()}")
        else:
            log(r.stdout.strip())


def run_web_research(topic: str | None):
    """Run research-scraper on a topic using web search."""
    step_print("STEP 2: Web Research (research-scraper)")

    # Build the research query from topic or avatar ICP
    if not topic:
        avatar_path = CONTEXT / "avatar.md"
        topic = "marketing agency founder ops automation AI"
        log(f"No topic specified, using default: '{topic}'")
        log(f"(Override with --topic 'your search query')")

    log(f"Research topic: {topic}")
    log("Note: research-scraper requires MCP web search tools to be available.")
    log("If MCP is not connected, this step will be skipped.")

    # Write a temp topic file for the research-scraper to pick up
    topic_file = RESEARCH / "_pending_topic.txt"
    topic_file.write_text(topic, encoding="utf-8")
    log(f"Topic saved to {topic_file}")
    log("")
    log("To run web research manually:")
    log(f"  1. Ensure MCP web search is connected in OpenClaw")
    log(f"  2. Run: spawn research-scraper (or use the research-scraper skill directly)")
    log(f"  3. Move output/research-raw.md → synco/research/research-raw.md")


def generate_synthesis():
    """Generate synthesis notes from extracted text."""
    step_print("STEP 3: Synthesis Notes")

    extracted_files = list(EXTRACTED.glob("*.txt"))
    if not extracted_files:
        log("No extracted files found. Run book extraction first.")
        return

    log(f"Found {len(extracted_files)} extracted file(s):")
    for f in extracted_files:
        log(f"  {f.name}")

    log("")
    log("To synthesize, spawn the synco-researcher subagent:")
    log(f"  sessions_spawn session:rhigden-synco with task: '")
    log(f"  Read {len(extracted_files)} extracted file(s) from synco/research/extracted/")
    log(f"  and write Obsidian-compatible synthesis notes to synco/research/")
    log("  Use the synco-researcher skill as your guide.'")


def summary():
    """Print a summary of what's in synco/research/."""
    step_print("SUMMARY: synco/research/")

    research_files = list(RESEARCH.glob("*.md"))
    extracted_files = list(EXTRACTED.glob("*.txt"))

    log(f"Research notes: {len(research_files)}")
    for f in research_files:
        log(f"  {f.name}")

    log(f"\nExtracted texts: {len(extracted_files)}")
    for f in extracted_files:
        log(f"  {f.name}")

    pending = RESEARCH / "_pending_topic.txt"
    if pending.exists():
        log(f"\nPending topic: {pending.read_text().strip()}")

    log("\nPipeline complete. Next:")
    log("  1. Spawn synco-researcher to synthesize extracted content")
    log("  2. Or: spawn research-scraper for web-based customer voice research")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="synco research pipeline")
    parser.add_argument("--web-only", action="store_true", help="Skip book extraction")
    parser.add_argument("--books-only", action="store_true", help="Skip web research")
    parser.add_argument("--topic", type=str, help="Topic for web research")
    args = parser.parse_args()

    print(f"\nsynco research pipeline — {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    if not args.web_only:
        extract_books()

    if not args.books_only:
        run_web_research(args.topic)

    summary()
