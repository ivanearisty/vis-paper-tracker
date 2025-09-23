"""
paper_data_generator.api

High-level API and CLI wrapper to ensure paper data is present.

Behavior:
- If outputs already exist in the package's `out/` folder, return them.
- If not, generate them by seeding from `vis2025_papers.json` and (optionally) fetching availability.
- If `force=True` (or `--force`), regenerate from scratch.

Outputs:
- `paper_index.json`
- `paper_availability.csv`

These live in the `out/` directory under the `paper_data_generator` project root
in this repo: `src/paper_data_generator/out/`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import os
from typing import Dict, Tuple

# Local imports
from .vis_paper_tracker import PaperSearcher


def _project_root() -> Path:
    """Return the project root for the paper_data_generator package (the folder with pyproject.toml)."""
    # This file lives at: .../src/paper_data_generator/src/paper_data_generator/api.py
    # project root is:   .../src/paper_data_generator
    return Path(__file__).resolve().parents[2]


def get_out_dir() -> Path:
    """Return the path to the `out/` directory for generator outputs.

    Resolution order:
    1) If env var `PAPER_DATA_OUT_DIR` is set, use it.
    2) If running from this monorepo (editable dev), use repo `out/` next to package.
    3) Otherwise, fall back to `./out` (relative to current working directory).
    """
    env_out = os.getenv("PAPER_DATA_OUT_DIR")
    if env_out:
        return Path(env_out).expanduser().resolve()

    project_root = _project_root()
    # Detect installed package by checking typical site/dist-packages parents
    if project_root.name in ("site-packages", "dist-packages"):
        return Path.cwd() / "out"

    # Prefer repo out/ in development
    return project_root / "out"


def _outputs_exist(out_dir: Path) -> bool:
    return (out_dir / "paper_index.json").exists() and (out_dir / "paper_availability.csv").exists()


def ensure_data(force: bool = False, update_if_missing: bool = True) -> Tuple[Path, Path]:
    """Ensure output data exists, generating if necessary.

    Args:
        force: If True, (re)generate outputs even if they already exist.
        update_if_missing: If True, perform online fetching when generating missing data.

    Returns:
        Tuple of paths: (index_path, csv_path)
    """
    out_dir = get_out_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    index_path = out_dir / "paper_index.json"
    csv_path = out_dir / "paper_availability.csv"

    if _outputs_exist(out_dir) and not force:
        # Nothing to do, return existing outputs
        return index_path, csv_path

    # Generate from scratch or refresh
    searcher = PaperSearcher(data_dir=str(out_dir))

    # Seed papers from bundled JSON if available
    vis_seed = Path(__file__).with_name("vis2025_papers.json")
    if vis_seed.exists():
        # Load list of dicts, then add to searcher
        with open(vis_seed, "r", encoding="utf-8") as f:
            papers_list = json.load(f)
        # Each item may not have tracking fields; the add method wraps as PaperInfo
        searcher.add_papers_from_list(papers_list)
    else:
        # Fallback: try scraping the VIS site to build a starting list
        papers = searcher.scrape_vis2025_papers()
        if papers:
            searcher.add_papers_from_list([p.__dict__ for p in papers])

    # If requested, fetch availability now; otherwise just write initial outputs
    if update_if_missing:
        searcher.update_all_papers()
    else:
        searcher.save_data()

    return index_path, csv_path


def load_index_data() -> Dict:
    """Load and return the JSON dict from `paper_index.json` in the out directory.

    Returns:
        Dict of paper entries keyed by title. Returns empty dict if not present.
    """
    index_path = get_out_dir() / "paper_index.json"
    if not index_path.exists():
        return {}
    with open(index_path, "r", encoding="utf-8") as f:
        return json.load(f)


def cli(argv: list[str] | None = None) -> int:
    """Console entry point for generating or returning paper data."""
    parser = argparse.ArgumentParser(description="Generate or return VIS paper data outputs")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate outputs from scratch even if they already exist",
    )
    parser.add_argument(
        "--no-update",
        action="store_true",
        help="Do not fetch online availability; only seed and write initial outputs",
    )
    args = parser.parse_args(argv)

    index_path, csv_path = ensure_data(force=args.force, update_if_missing=not args.no_update)
    print(f"paper_index.json: {index_path}")
    print(f"paper_availability.csv: {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
