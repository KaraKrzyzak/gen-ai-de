"""Run every source from list_schedule.yml and merge the results.

Usage:
    uv run python run.py
    uv run python run.py --only "Akademia Artystyczna"
    uv run python run.py --out-dir /Volumes/workspace/default/gym_schedule

Without --out-dir (and without GYM_SCHEDULE_OUT_DIR) it works as before: it overwrites
output/events.csv, clubs.csv and errors.csv (the untouched old version is run_old.py).

With --out-dir every run ADDS new CSV files and never overwrites old ones (incremental load):
    <out-dir>/events/load_date=2026-12-01/events_20261201_040000.csv
    <out-dir>/clubs/load_date=2026-12-01/clubs_20261201_040000.csv
    <out-dir>/errors/load_date=2026-12-01/errors_20261201_040000.csv   (only if a source failed)
The time in the names is UTC. The Databricks bronze job (databricks/bronze/) reads these files.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import register_parsers  # noqa: F401  (registers all parsers)
from loader import DEFAULT_CONFIG_PATH, load_schedules
from registry import get_parser

log = logging.getLogger("schedules")


def clean_config(record: dict) -> dict:
    """Drop NaN values that pandas adds for keys missing in some YAML entries."""
    return {k: v for k, v in record.items() if not (isinstance(v, float) and pd.isna(v))}


def run(config_path: Path, only: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (events, clubs, errors). `clubs` is the full YAML table, one row per club."""
    clubs = load_schedules(config_path)
    sources = clubs
    if "enabled" in sources.columns:  # `enabled: false` in the YAML skips a source
        sources = sources[sources["enabled"].fillna(True).astype(bool)]
    if only:
        sources = sources[sources["name"] == only]

    frames: list[pd.DataFrame] = []
    errors: list[dict] = []
    for record in sources.to_dict("records"):
        config = clean_config(record)
        name = config["name"]
        try:
            frame = get_parser(config["parser"])(config).copy()
            frame["source"] = name          # the YAML name is the single source id
            frames.append(frame)
            log.info("%s: %d rows", name, len(frame))
        except Exception as exc:            # one broken source must not stop the others
            log.exception("%s failed", name)
            errors.append({"source": name, "error": repr(exc)})

    events = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    if not events.empty:
        events["loaded_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        events = events[["source"] + [c for c in events.columns if c != "source"]]
    # Club metadata is NOT repeated in events; join on events.source == clubs.name.
    return events, clubs.reset_index(drop=True), pd.DataFrame(errors)


def write_increment(tables: dict[str, pd.DataFrame], out_dir: Path) -> None:
    """Add one new CSV per table under <out_dir>/<table>/load_date=<date>/ (never overwrites)."""
    now = datetime.now(timezone.utc)
    for name, frame in tables.items():
        if frame.empty:
            continue
        folder = out_dir / name / f"load_date={now.date().isoformat()}"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{name}_{now.strftime('%Y%m%d_%H%M%S')}.csv"
        frame.to_csv(target, index=False, encoding="utf-8")  # plain UTF-8, read by Spark
        log.info("wrote %s", target)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cli = argparse.ArgumentParser()
    cli.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    cli.add_argument("--only", help="run a single source by its YAML name")
    cli.add_argument("--out", type=Path, default=DEFAULT_CONFIG_PATH.parent / "output")
    cli.add_argument("--out-dir", type=Path, default=os.environ.get("GYM_SCHEDULE_OUT_DIR") or None,
                     help="add new files here every run instead of overwriting --out")
    args = cli.parse_args()

    events, clubs, errors = run(args.config, args.only)
    if not errors.empty:
        log.warning("%d source(s) failed: %s", len(errors), ", ".join(errors["source"]))

    if args.out_dir:
        write_increment({"events": events, "clubs": clubs, "errors": errors}, Path(args.out_dir))
        return 1 if events.empty else 0  # nothing scraped at all -> the Databricks job shows as failed

    args.out.mkdir(parents=True, exist_ok=True)
    events.to_csv(args.out / "events.csv", index=False, encoding="utf-8-sig")
    clubs.to_csv(args.out / "clubs.csv", index=False, encoding="utf-8-sig")
    (args.out / "errors.csv").unlink(missing_ok=True)  # drop stale errors from earlier runs
    if not errors.empty:
        errors.to_csv(args.out / "errors.csv", index=False, encoding="utf-8-sig")
    print(events.head(10).to_string())
    return 0


if __name__ == "__main__":
    # Exit only on failure: Databricks runs scripts through IPython, which reports even
    # sys.exit(0) (SystemExit: 0) as a failed run.
    exit_code = main()
    if exit_code:
        sys.exit(exit_code)
