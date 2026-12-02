-- Silver setup for knowledge chunks (RAG). Run ONCE (SQL editor or a SQL task).
-- Free Edition: everything lives in workspace.default. (Names are repeated in build.py.)

-- One row = one chunk (~800 characters, 200 overlap with the previous one) of one document.
-- Change Data Feed is switched on so a Databricks Vector Search index (Delta Sync) can use this
-- table later without changes.
CREATE TABLE IF NOT EXISTS workspace.default.silver_knowledge_chunks (
  chunk_id        STRING COMMENT 'sha256(doc_id|chunk_version|chunk_index): stable key, used by the embeddings/vector index',
  doc_id          STRING COMMENT 'content_hash of the source file in bronze',
  domain          STRING COMMENT 'medical, fitness, ...',
  file_name       STRING,
  source          STRING COMMENT 'from the header line "Zrodlo:"',
  link            STRING COMMENT 'from the header line "Link:"',
  published_raw   STRING COMMENT 'from the header line "Data publikacji:" as written',
  published_date  DATE   COMMENT 'parsed from published_raw, NULL if the format is not recognised',
  chunk_index     INT    COMMENT '0-based position of the chunk inside the document',
  chunk_text      STRING,
  char_count      INT,
  chunk_version   STRING COMMENT 'chunking rules, e.g. c800_200 = size 800, overlap 200',
  _created_at     TIMESTAMP
)
COMMENT 'Knowledge documents cut into overlapping chunks for RAG. Append only, one chunk_version can coexist with another.'
TBLPROPERTIES (delta.enableChangeDataFeed = true);
