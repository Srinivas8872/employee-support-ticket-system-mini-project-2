#!/usr/bin/env python3
"""CLI script to index resolved SQLite support tickets into ChromaDB."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
FS_API_DIR = SCRIPT_DIR.parent
if str(FS_API_DIR) not in sys.path:
    sys.path.insert(0, str(FS_API_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(FS_API_DIR / ".env")

from database import SessionLocal  # noqa: E402
from services import vector_store  # noqa: E402
from services.knowledge_base import IndexingSummary, index_resolved_tickets  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for resolved-ticket indexing."""
    parser = argparse.ArgumentParser(
        description="Index resolved SQLite support tickets into ChromaDB."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-generate embeddings and upsert even for unchanged resolved tickets.",
    )
    parser.add_argument(
        "--no-prune",
        action="store_true",
        help="Skip removing tickets from ChromaDB that are no longer resolved.",
    )
    return parser.parse_args(argv)


def run_indexing(*, force: bool = False, prune: bool = True) -> IndexingSummary:
    """Execute resolved-ticket indexing using a read-only database session."""
    db = SessionLocal()
    try:
        return index_resolved_tickets(
            db,
            skip_unchanged=not force,
            prune_ineligible=prune,
        )
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    """CLI entry point displaying indexing counts without exposing secrets."""
    args = parse_args(argv)
    summary = run_indexing(force=args.force, prune=not args.no_prune)
    collection_count = vector_store.get_collection().count()

    print("Knowledge-Base Indexing Summary:")
    print(f"  Processed : {summary.processed}")
    print(f"  Indexed   : {summary.indexed}")
    print(f"  Skipped   : {summary.skipped}")
    print(f"  Failed    : {summary.failed}")
    print(f"  Removed   : {summary.removed}")
    print(f"  KB Count  : {collection_count}")

    return 0 if summary.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
