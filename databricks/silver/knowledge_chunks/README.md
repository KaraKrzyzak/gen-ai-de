# Silver: knowledge chunks

`bronze_knowledge_docs` (one row per file) -> `silver_knowledge_chunks` (one row per ~800-character chunk, 200 overlap).

| File | What it does |
|---|---|
| `setup.sql` | Creates the table once. Change Data Feed is on, so a Vector Search index can follow it later. |
| `build.py` | Cuts documents into chunks with Spark and adds only the chunks that are not there yet. |

## How to run
1. Run `setup.sql` once (SQL editor).
2. Run `build.py` (Python script task after the bronze `load.py`, or from a notebook/serverless).
3. Check:
```sql
SELECT domain, chunk_version, COUNT(*) chunks, AVG(char_count) avg_len FROM workspace.default.silver_knowledge_chunks GROUP BY ALL;
SELECT source, link, published_date, chunk_index, chunk_text FROM workspace.default.silver_knowledge_chunks LIMIT 10;
```

Options: `--size 1000 --overlap 150` creates a new `chunk_version` next to the old one; always filter by `chunk_version` when reading.
