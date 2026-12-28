#!/usr/bin/env python3
"""Save ten memories into a temporary database and search them with FTS."""

import tempfile
from pathlib import Path

from fast_crewai import AcceleratedSQLiteWrapper


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        db = AcceleratedSQLiteWrapper(str(Path(directory) / "memories.db"))
        topics = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"]
        for i, topic in enumerate(topics):
            db.save_memory(
                task_description=f"{topic} report {i}",
                metadata={"topic": topic},
                datetime="2026-01-01T00:00:00Z",
                score=float(i),
            )
        for result in db.search_memories_fts("alpha", limit=5):
            print(result["task_description"], result.get("rank"))
        # Release the database handle before TemporaryDirectory removes the
        # directory; Windows refuses to delete an open database file.
        del db


if __name__ == "__main__":
    main()
