# Bronze layer: knowledge documents (RAG) on Databricks Free Edition

Everything lives in `workspace.default` (no new catalogs/schemas in Free Edition).

| What | Name |
|---|---|
| Volume | `workspace.default.knowledge` -> `/Volumes/workspace/default/knowledge/` |
| Table | `workspace.default.bronze_knowledge_docs` (one row per file: `domain`, `path`, `text`, `content_hash`, ...) |
| Files | `setup.sql` (creates volume + table, run once), `load.py` (Auto Loader) |

One folder per **domain** (area of knowledge); the folder name becomes the `domain` column:

```
/Volumes/workspace/default/knowledge/medical/txt/*.txt     <- the 214 files from dyploma_llm_rag/TEXT_medic_trials/seperated_texts
/Volumes/workspace/default/knowledge/fitness/txt/*.txt     <- later: a new domain = a new folder, no code change
```

Upload (once, and again whenever you add files): *Catalog -> workspace -> default -> knowledge -> create the
folders -> Upload to this volume* (drag and drop the files). Then run `load.py` (as a job task or
in a notebook). It loads only files that were not loaded before.

Convention for new sources: start each file with the same header the medical files have, so one
silver parser handles every domain:

```
Źródło: <site or organisation>
Link: <url>

Data publikacji: <date>        (optional)
<text...>
```

Check: `SELECT domain, count(*) FROM workspace.default.bronze_knowledge_docs GROUP BY 1;` (expect 214 for `medical`).
