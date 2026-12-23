"""Build the assistant's knowledge index from the documents in knowledge_base/.

Usage (from the backend/ folder, venv active):
    python -m scripts.ingest_knowledge_base [--folder PATH]

Replaces the whole `animal_care_knowledge` collection, so run it again after any document is
added, edited or removed. The first run downloads the embedding model (~90 MB).
"""
import argparse
import sys
from pathlib import Path

from app.ai.animal_care_rag import get_knowledge_base, knowledge_base_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest the PAWRESQ animal-care knowledge base")
    parser.add_argument("--folder", type=Path, default=knowledge_base_dir())
    args = parser.parse_args()
    if not args.folder.is_dir():
        print(f"Folder not found: {args.folder}")
        return 1
    kb = get_knowledge_base()
    if kb is None:
        print("The assistant is disabled (ASSISTANT_ENABLED=false) or could not start; see the log above.")
        return 1
    n = kb.ingest(args.folder)
    print(f"Indexed {n} chunks from {args.folder}")
    for doc in sorted({c['source'] for c in kb.index.all_metadata()}):
        print("  -", doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
