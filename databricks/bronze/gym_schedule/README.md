# Bronze layer on Databricks (Free Edition)

Everything lives in `workspace.default` because Free Edition cannot create catalogs or schemas.

| What | Name |
|---|---|
| Volume (raw files) | `workspace.default.gym_schedule` -> `/Volumes/workspace/default/gym_schedule/` |
| Table: classes | `workspace.default.bronze_gym_events` |
| Table: clubs | `workspace.default.bronze_gym_clubs` |

Bronze = raw: every column is `STRING`, rows are only ever appended, and each row keeps
`load_date` (from the folder), `_source_file` and `_ingested_at`. Types and cleaning come later (silver).

## Files

| File | Purpose |
|---|---|
| `setup.sql` | Run once: creates the volume and `bronze_gym_events`. |
| `load.py` | Auto Loader: reads only NEW csv files from the volume and appends them to the two bronze tables. Creates `bronze_gym_clubs` itself (its columns follow `list_schedule.yml`). |

## Set up (once)

1. Run `setup.sql` in the SQL editor.
2. Job (daily), two Python script tasks from the Git folder of this repo, the second depends on the first:
   1. `scrape`: `data_capture/schedule/run.py`, parameters `["--out-dir", "/Volumes/workspace/default/gym_schedule"]`
   2. `bronze_load`: `databricks/bronze/load.py` (no parameters; defaults point to `workspace.default.gym_schedule`)
3. After changing code on `main`, press *Pull* in the workspace Git folder.

## Check

```sql
SELECT load_date, count(*) FROM workspace.default.bronze_gym_events GROUP BY 1 ORDER BY 1;
SELECT source, count(*) FROM workspace.default.bronze_gym_events GROUP BY 1;
```

Running `load.py` twice adds nothing the second time (Auto Loader remembers loaded files in `_checkpoints/`).
To reload everything from scratch: drop the tables and delete the `_checkpoints/` folder in the volume.

## Not tested

This code could not be run outside Databricks. First run: check the row count against the
`events_*.csv` files and look at `bronze_gym_clubs` columns (new YAML keys land in `_rescued_data`).
