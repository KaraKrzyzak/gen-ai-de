"""Bronze load for knowledge documents: new .txt files in the volume -> one Delta table (Auto Loader).

    databricks/bronze/knowledge_docs/load.py
    databricks/bronze/knowledge_docs/load.py --catalog workspace --schema default --volume knowledge

Layout:  /Volumes/<catalog>/<schema>/<volume>/<domain>/.../*.txt     (e.g. medical/txt/, fitness/txt/)
Table:   <catalog>.<schema>.bronze_knowledge_docs                    (created by setup.sql)

The domain is the first folder under the volume, so adding a new area of knowledge only needs a
new folder with files in it. Only new files are loaded (Auto Loader remembers them), so the
script can be run again after uploading more documents.
"""
from __future__ import annotations

import argparse

from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("--catalog", default="workspace")
    cli.add_argument("--schema", default="default")
    cli.add_argument("--volume", default="knowledge")
    # parse_known_args: Databricks runs scripts in an IPython kernel that adds its own "-f <file>" argument
    args, _ = cli.parse_known_args()

    spark = SparkSession.builder.getOrCreate()
    volume = f"/Volumes/{args.catalog}/{args.schema}/{args.volume}"
    table = f"{args.catalog}.{args.schema}.bronze_knowledge_docs"

    files = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "binaryFile")  # path, modificationTime, length, content (bytes)
        .option("pathGlobFilter", "*.txt")
        .load(f"{volume}/")
    )
    docs = files.select(
        F.regexp_extract("path", f"{volume}/([^/]+)/", 1).alias("domain"),
        F.col("path"),
        F.element_at(F.split("path", "/"), -1).alias("file_name"),
        F.col("modificationTime").alias("modification_time"),
        F.col("length"),
        F.sha2("content", 256).alias("content_hash"),
        F.col("content").cast("string").alias("text"),  # bytes -> UTF-8 text
        F.current_timestamp().alias("_ingested_at"),
    )
    (
        docs.writeStream.option("checkpointLocation", f"{volume}/_checkpoints/knowledge_docs")
        .trigger(availableNow=True)  # process what is new, then stop
        .toTable(table)
        .awaitTermination()
    )
    spark.sql(f"SELECT domain, count(*) AS files FROM {table} GROUP BY domain ORDER BY domain").show()


if __name__ == "__main__":
    main()
