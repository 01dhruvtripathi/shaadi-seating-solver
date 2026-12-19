"""Stage pure-stdlib backend code and demo data into backend/dist_src/ for SAM.

Cross-platform (Windows/Linux), pure Python stdlib only.
Copies:
  - backend/lambdas/*.py -> backend/dist_src/lambdas/
  - solver/*.py          -> backend/dist_src/solver/
  - data/*.json          -> backend/dist_src/data/
Writes an empty backend/dist_src/requirements.txt (no external deps or layers).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = REPO_ROOT / "backend" / "dist_src"

COPY_SPECS: tuple[tuple[Path, str, str], ...] = (
    (REPO_ROOT / "backend" / "lambdas", "lambdas", "*.py"),
    (REPO_ROOT / "solver", "solver", "*.py"),
    (REPO_ROOT / "data", "data", "*.json"),
)


def _format_bytes(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def stage_backend() -> tuple[int, int]:
    """Rebuild backend/dist_src/ and return (file_count, total_bytes)."""
    # Validate all source directories before deleting the previous staging dir.
    planned: list[tuple[Path, Path]] = []
    for src_dir, dest_subdir, pattern in COPY_SPECS:
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Required source directory not found: {src_dir}")
        matches = sorted(p for p in src_dir.glob(pattern) if p.is_file())
        if not matches:
            raise FileNotFoundError(
                f"No files matching {pattern!r} found in {src_dir}"
            )
        for src_file in matches:
            planned.append((src_file, DIST_DIR / dest_subdir / src_file.name))

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    file_count = 0
    total_bytes = 0
    for src_file, dest_file in planned:
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dest_file)
        file_count += 1
        total_bytes += dest_file.stat().st_size

    req_file = DIST_DIR / "requirements.txt"
    req_file.write_text("", encoding="utf-8")
    file_count += 1
    total_bytes += req_file.stat().st_size

    return file_count, total_bytes


def main() -> int:
    try:
        file_count, total_bytes = stage_backend()
    except Exception as exc:
        print(f"ERROR staging backend: {exc}", file=sys.stderr)
        return 1

    print(
        f"Staged {file_count} files ({_format_bytes(total_bytes)}, {total_bytes} bytes) "
        f"into {DIST_DIR}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
