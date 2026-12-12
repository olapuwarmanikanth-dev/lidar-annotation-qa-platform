"""Command-line tools: generate synthetic data, seed demo data, reset the database.

Usage (from backend/):
    python -m app.cli generate --out ../sample_data
    python -m app.cli seed
    python -m app.cli reset-db --yes
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app import synthetic


def cmd_generate(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    scene = synthetic.generate_scene(seed=args.seed)
    (out / "synthetic-urban-001.json").write_text(
        synthetic.scene_to_json(scene), encoding="utf-8", newline="\n"
    )
    (out / "synthetic-urban-001.csv").write_text(
        synthetic.scene_to_csv(scene), encoding="utf-8", newline="\n"
    )
    (out / "injected-defects.json").write_text(
        synthetic.defects_manifest(scene), encoding="utf-8", newline="\n"
    )
    print(f"wrote synthetic dataset ({len(scene.frames)} frames) to {out}")
    return 0


def cmd_seed(_: argparse.Namespace) -> int:
    from app.seed import seed_all

    seed_all()
    return 0


def cmd_reset_db(args: argparse.Namespace) -> int:
    if not args.yes:
        print("refusing to reset without --yes (this drops all data)", file=sys.stderr)
        return 2
    from app.seed import reset_database

    reset_database()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lidar-qa")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="write the synthetic sample dataset")
    gen.add_argument("--out", default="../sample_data")
    gen.add_argument("--seed", type=int, default=42)
    gen.set_defaults(func=cmd_generate)

    seed = sub.add_parser("seed", help="seed roles, demo users, rule set and sample dataset")
    seed.set_defaults(func=cmd_seed)

    reset = sub.add_parser("reset-db", help="drop and recreate schema via Alembic, then seed")
    reset.add_argument("--yes", action="store_true")
    reset.set_defaults(func=cmd_reset_db)

    args = parser.parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
