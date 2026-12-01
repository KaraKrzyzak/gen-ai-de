-- Bronze setup. Run ONCE (Databricks SQL editor, or a SQL task in the job).
-- Free Edition: no new catalogs/schemas, so everything lives in workspace.default.
-- (Names are repeated in load.py; change them in both places.)

-- Raw files written by data_capture/schedule/run.py --out-dir /Volumes/workspace/default/gym_schedule
CREATE VOLUME IF NOT EXISTS workspace.default.gym_schedule
COMMENT 'Raw CSV files from the schedule scraper: events/, clubs/, errors/ and _checkpoints/';

-- Bronze = raw, everything as STRING, append only. Types are fixed later, in silver.
-- Columns = EVENT_COLUMNS from data_capture/schedule/models.py + loaded_at (+ load_date from the folder name).
CREATE TABLE IF NOT EXISTS workspace.default.bronze_gym_events (
  source        STRING,
  title         STRING,
  weekday       STRING,
  start_time    STRING,
  start         STRING,
  end           STRING,
  duration_min  STRING,
  instructors   STRING,
  spots_total   STRING,
  spots_booked  STRING,
  spots_free    STRING,
  room          STRING,
  category      STRING,
  level         STRING,
  price         STRING,
  url           STRING,
  loaded_at     STRING,
  load_date     STRING,
  _source_file  STRING,
  _ingested_at  TIMESTAMP
)
COMMENT 'Raw class events, one row per class per scrape. Append only.';

-- workspace.default.bronze_gym_clubs is created by load.py (its columns follow list_schedule.yml,
-- so they change when you add a key to the YAML).
