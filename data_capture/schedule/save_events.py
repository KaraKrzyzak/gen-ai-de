"""Save the Scheduler task's output/events.csv into a Unity Catalog table.

Runs as the `save_events` task of the Scheduler job, after the `Scheduler`
task has written output/events.csv. The `events` DataFrame variable holds
the data; it is printed and then saved with saveAsTable().
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession, functions as F

spark = SparkSession.builder.getOrCreate()

CSV_PATH = Path("/Workspace/Users/kkarola1203@gmail.com/gen-ai-de/data_capture/schedule/output/events.csv")
TABLE = "labuser_kkarola1203.genai.events"


def main() -> None:
    pdf = pd.read_csv(CSV_PATH, encoding="utf-8-sig")
    # NaN -> None so Arrow maps mixed/empty columns to nullable values
    pdf = pdf.astype(object).where(pdf.notna(), None)

    events = spark.createDataFrame(pdf)  # the `events` DataFrame

    # all-null columns (e.g. price) infer as `void`, which cannot be stored
    for field in events.schema.fields:
        if field.dataType.typeName() == "void":
            events = events.withColumn(field.name, F.col(field.name).cast("string"))

    print(events.count(), "rows")
    events.show(10, truncate=False)  # print the DataFrame

    events.write.mode("overwrite").saveAsTable(TABLE)  # save to the table
    print(f"Saved to {TABLE}")


if __name__ == "__main__":
    main()
