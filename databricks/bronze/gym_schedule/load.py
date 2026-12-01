"""Bronze load: new CSV files in the volume -> Delta tables, append only (Auto Loader).

Run as a Python script task AFTER the scrape task. Only files that were not read before are
loaded (Auto Loader remembers them in the checkpoint), so running it twice adds nothing twice.

    databricks/bronze/load.py                                   (defaults below)
    databricks/bronze/load.py --catalog workspace --schema default --volume gym_schedule

Tables:  <catalog>.<schema>.bronze_gym_events  (created by setup.sql)
         <catalog>.<schema>.bronze_gym_clubs   (created here, columns follow the YAML)
"""
from __future__ import annotations

import argparse

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# Same columns as bronze_gym_events in setup.sql (load_date comes from the load_date=... folder).
EVENTS_SCHEMA = (
    "source STRING, title STRING, weekday STRING, start_time STRING, start STRING, end STRING, "
    "duration_min STRING, instructors STRING, spots_total STRING, spots_booked STRING, "
    "spots_free STRING, room STRING, category STRING, level STRING, price STRING, url STRING, "
    "loaded_at STRING, load_date STRING"
)


def load(spark, volume: str, folder: str, table: str, schema: str | None = None) -> None:
    reader = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("header", "true")
    )
    if schema:  # events: fixed columns
        reader = reader.schema(schema)
    else:  # clubs: columns come from the files; unknown new ones go to _rescued_data
        reader = (
            reader.option("cloudFiles.schemaLocation", f"{volume}/_checkpoints/{folder}_schema")
            .option("cloudFiles.schemaEvolutionMode", "rescue")
        )
    df = reader.load(f"{volume}/{folder}/")
    df = df.toDF(*[c.replace(".", "_") for c in df.columns])  # medicover.dance -> medicover_dance
    df = df.withColumn("_source_file", F.col("_metadata.file_path")).withColumn(
        "_ingested_at", F.current_timestamp()
    )
    (
        df.writeStream.option("checkpointLocation", f"{volume}/_checkpoints/{folder}")
        .option("mergeSchema", "true")
        .trigger(availableNow=True)  # process what is new, then stop
        .toTable(table)
        .awaitTermination()
    )
    print(f"{table}: {spark.table(table).count()} rows in total")


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("--catalog", default="workspace")
    cli.add_argument("--schema", default="default")
    cli.add_argument("--volume", default="gym_schedule")
    args = cli.parse_args()

    spark = SparkSession.builder.getOrCreate()
    volume = f"/Volumes/{args.catalog}/{args.schema}/{args.volume}"
    prefix = f"{args.catalog}.{args.schema}"
    load(spark, volume, "events", f"{prefix}.bronze_gym_events", EVENTS_SCHEMA)
    load(spark, volume, "clubs", f"{prefix}.bronze_gym_clubs")


if __name__ == "__main__":
    main()
