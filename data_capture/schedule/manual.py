"""Parser for hand-typed timetables (studios that only publish an image/PDF/Instagram post).

You edit `manual_events.csv` (next to this file, Excel/Notepad, save as CSV UTF-8) and commit it.
The rows whose `source` equals the club's YAML name become that club's events, then they go
through run.py like any other source (output files -> Databricks bronze, nothing extra to load).

Columns (only `source`, `title`, `weekday`, `start_time` are required):
  source        club name, EXACTLY as `name` in list_schedule.yml
  title         class name
  weekday       0-6 (0 = Monday) or a Polish/English day name (poniedziałek, pn, mon...)
  start_time    HH:MM
  duration_min  minutes (optional)
  instructors   names separated by ";" (optional)
  room, category, level, price, url   (optional)
  start         full date-time "2026-12-10 18:00" for a ONE-OFF dated class (optional;
                then weekday/start_time are derived from it)

YAML entry example:
  - name: "So Fly"
    url: "https://sofly.com.pl/grafik-4/"
    parser: "manual"
    file: "manual_events.csv"      # optional, default manual_events.csv
    schedule_type: "static"
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from models import ClassEvent, events_to_frame
from registry import register

DEFAULT_FILE = "manual_events.csv"
DAYS = {
    "poniedziałek": 0, "poniedzialek": 0, "pn": 0, "pon": 0, "mon": 0, "monday": 0,
    "wtorek": 1, "wt": 1, "tue": 1, "tuesday": 1,
    "środa": 2, "sroda": 2, "śr": 2, "sr": 2, "wed": 2, "wednesday": 2,
    "czwartek": 3, "cz": 3, "czw": 3, "thu": 3, "thursday": 3,
    "piątek": 4, "piatek": 4, "pt": 4, "pią": 4, "fri": 4, "friday": 4,
    "sobota": 5, "sb": 5, "sob": 5, "sat": 5, "saturday": 5,
    "niedziela": 6, "nd": 6, "nie": 6, "sun": 6, "sunday": 6,
}


def _text(value) -> str | None:
    return None if pd.isna(value) or str(value).strip() == "" else str(value).strip()


def _number(value, cast):
    text = _text(value)
    return cast(text.replace(",", ".")) if text else None


def _weekday(value) -> int | None:
    text = _text(value)
    if text is None:
        return None
    if text.isdigit():
        number = int(text)
        if 0 <= number <= 6:
            return number
    if text.lower() in DAYS:
        return DAYS[text.lower()]
    raise ValueError(f"bad weekday {text!r} (use 0-6 or a day name)")


def parse_rows(frame: pd.DataFrame, club: str, link: str | None) -> list[ClassEvent]:
    events: list[ClassEvent] = []
    for number, row in frame[frame["source"].str.strip() == club].iterrows():
        try:
            start = pd.to_datetime(_text(row.get("start"))).to_pydatetime() if _text(row.get("start")) else None
            title = _text(row.get("title"))
            if not title:
                raise ValueError("empty title")
            instructors = [i.strip() for i in (_text(row.get("instructors")) or "").split(";") if i.strip()]
            event = ClassEvent(
                source="",  # filled in by run.py from the YAML name
                title=title,
                weekday=_weekday(row.get("weekday")),
                start_time=_text(row.get("start_time")),
                start=start,
                duration_min=_number(row.get("duration_min"), int),
                instructors=instructors,
                room=_text(row.get("room")),
                category=_text(row.get("category")),
                level=_text(row.get("level")),
                price=_number(row.get("price"), float),
                url=_text(row.get("url")) or link,
                raw=row.dropna().to_dict(),
            )
            if event.weekday is None or event.start_time is None:
                raise ValueError("weekday and start_time are required (or give `start`)")
            events.append(event)
        except Exception as exc:  # point at the CSV line so it is easy to fix
            raise ValueError(f"{club}: manual CSV line {number + 2}: {exc}") from exc
    return events


@register("manual")
def schedule_manual(config: dict) -> pd.DataFrame:
    path = Path(__file__).parent / config.get("file", DEFAULT_FILE)
    frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig", skip_blank_lines=True)
    frame.columns = [c.strip().lower() for c in frame.columns]
    if "source" not in frame.columns:
        raise ValueError(f"{path.name} needs a 'source' column")
    frame = frame.dropna(subset=["source"])
    return events_to_frame(parse_rows(frame, config["name"], config.get("url")))
