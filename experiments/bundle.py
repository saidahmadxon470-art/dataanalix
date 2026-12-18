"""Packs exactly what a notebook needs to run the evaluation: code and synthetic data.

    python experiments/bundle.py --out dataanalix-lab-bundle.zip

An allowlist, so `.env`, the database, uploads and git history cannot slip in."""

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = (
    ("analysis-engine", ("pyproject.toml", "README.md", "src/**/*.py")),
    ("services/api", ("pyproject.toml", "app/**/*.py", "knowledge/*.json",
                      "evaluation/*.json", "evaluation/cases/*.json",
                      "evaluation/datasets/*.csv")),
    ("experiments", ("*.py", "*.json", "lab/*.py", "training/*.jsonl", "training/*.json")),
)  # fmt: skip


def files() -> list[Path]:
    found = set()
    for folder, patterns in INCLUDE:
        for pattern in patterns:
            found |= {p for p in (ROOT / folder).glob(pattern) if p.is_file()}
    return sorted(found)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", type=Path, default=Path("dataanalix-lab-bundle.zip"))
    args = p.parse_args(argv)
    chosen = files()
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in chosen:
            bundle.write(path, path.relative_to(ROOT).as_posix())
    print(f"{len(chosen)} files -> {args.out} ({args.out.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
