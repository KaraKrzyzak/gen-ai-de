"""Silver: bronze_knowledge_docs -> silver_knowledge_chunks (overlapping character chunks), pure Spark.

Run as a Python script task AFTER databricks/bronze/knowledge_docs/load.py.

    databricks/silver/knowledge_chunks/build.py                       (800 chars, 200 overlap)
    databricks/silver/knowledge_chunks/build.py --size 1000 --overlap 150

Incremental and safe to repeat: only chunks whose chunk_id is not in the silver table yet are
added. A new document -> its chunks are added. A different --size/--overlap -> a new chunk_version,
so the new chunks are added next to the old ones (filter by chunk_version when you use them).

How a document is cut:
  1. the header lines "Zrodlo: / Link: / Data publikacji:" are read into columns and removed from the text,
  2. whitespace is tidied, then a window of `size` characters moves forward by `size - overlap`,
  3. the last tiny piece that is already fully inside the previous chunk is dropped.
A cut can fall in the middle of a word; the 200-character overlap makes up for it.
"""
from __future__ import annotations

import argparse

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# Header lines, with or without Polish letters, any case, e.g. "Źródło: https://..." (multi-line mode).
SOURCE_RE = r"(?im)^\s*(?:Źródło|Zrodlo)\s*:\s*(.*?)\s*$"
LINK_RE = r"(?im)^\s*Link\s*:\s*(.*?)\s*$"
DATE_RE = r"(?im)^\s*Data publikacji\s*:\s*(.*?)\s*$"
HEADER_LINES_RE = r"(?im)^\s*(?:Źródło|Zrodlo|Link|Data publikacji)\s*:.*$"


def build_chunks(docs, size: int, overlap: int):
    step = size - overlap
    version = f"c{size}_{overlap}"

    df = (
        docs.dropDuplicates(["domain", "content_hash"])
        .withColumn("source", F.regexp_extract("text", SOURCE_RE, 1))
        .withColumn("link", F.regexp_extract("text", LINK_RE, 1))
        .withColumn("published_raw", F.regexp_extract("text", DATE_RE, 1))
        .withColumn("body", F.regexp_replace("text", HEADER_LINES_RE, ""))
        .withColumn("body", F.trim(F.regexp_replace("body", r"[ \t]+", " ")))
        .withColumn("body", F.regexp_replace("body", r"\n{3,}", "\n\n"))
    )
    # start positions 0, step, 2*step ...; keep a later window only if it adds new text
    starts = F.expr(
        f"filter(sequence(0, greatest(length(body) - 1, 0), {step}), "
        f"s -> s = 0 OR s + {overlap} < length(body))"
    )
    df = df.select("*", F.posexplode(starts).alias("chunk_index", "start")).filter(F.length("body") > 0)

    chunk_text = F.expr(f"substring(body, start + 1, {size})")
    published = F.coalesce(
        F.expr("try_to_date(published_raw, 'yyyy-MM-dd')"),
        F.expr("try_to_date(published_raw, 'dd.MM.yyyy')"),
        F.expr("try_to_date(published_raw, 'dd-MM-yyyy')"),
    )
    return df.select(
        F.sha2(F.concat_ws("|", "content_hash", F.lit(version), F.col("chunk_index").cast("string")), 256).alias("chunk_id"),
        F.col("content_hash").alias("doc_id"),
        "domain",
        "file_name",
        F.when(F.col("source") != "", F.col("source")).alias("source"),
        F.when(F.col("link") != "", F.col("link")).alias("link"),
        F.when(F.col("published_raw") != "", F.col("published_raw")).alias("published_raw"),
        published.alias("published_date"),
        F.col("chunk_index").cast("int"),
        chunk_text.alias("chunk_text"),
        F.length(chunk_text).cast("int").alias("char_count"),
        F.lit(version).alias("chunk_version"),
        F.current_timestamp().alias("_created_at"),
    )


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("--catalog", default="workspace")
    cli.add_argument("--schema", default="default")
    cli.add_argument("--size", type=int, default=800)
    cli.add_argument("--overlap", type=int, default=200)
    args, _ = cli.parse_known_args()  # tolerate extra args added by notebooks / IPython (-f ...)
    if not 0 <= args.overlap < args.size:
        raise SystemExit("overlap must be >= 0 and smaller than size")

    spark = SparkSession.builder.getOrCreate()
    prefix = f"{args.catalog}.{args.schema}"
    target = f"{prefix}.silver_knowledge_chunks"

    chunks = build_chunks(spark.table(f"{prefix}.bronze_knowledge_docs"), args.size, args.overlap)
    new_chunks = chunks.join(spark.table(target).select("chunk_id"), "chunk_id", "left_anti")
    new_chunks.write.mode("append").saveAsTable(target)

    total = spark.table(target).count()
    print(f"{target}: {total} chunks in total")
    spark.table(target).groupBy("domain", "chunk_version").count().show()


if __name__ == "__main__":
    main()
