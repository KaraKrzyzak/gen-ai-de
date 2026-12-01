-- Bronze setup for knowledge documents (text for RAG). Run ONCE (SQL editor or a SQL task).
-- Free Edition: no new catalogs/schemas, so everything lives in workspace.default.
-- (Names are repeated in load.py; change them in both places.)
-- ---------------------------------------------------------------------------------------------
-- Knowledge documents (text for RAG). One volume, one folder per "domain" (dzial wiedzy):
--   /Volumes/workspace/default/knowledge/medical/txt/*.txt
--   /Volumes/workspace/default/knowledge/fitness/txt/*.txt      <- a new domain = a new folder, no code change
-- ---------------------------------------------------------------------------------------------
CREATE VOLUME IF NOT EXISTS workspace.default.knowledge
COMMENT 'Raw knowledge documents for RAG, one folder per domain: medical/, fitness/, ...';

-- Bronze = the file as it is: whole text in one row + file metadata. No parsing here
-- (the "Zrodlo / Link / Data publikacji" header lines are parsed later, in silver).
CREATE TABLE IF NOT EXISTS workspace.default.bronze_knowledge_docs (
  domain             STRING     COMMENT 'folder under the volume root, e.g. medical',
  path               STRING     COMMENT 'full path of the file in the volume',
  file_name          STRING,
  modification_time  TIMESTAMP,
  length             BIGINT     COMMENT 'file size in bytes',
  content_hash       STRING     COMMENT 'sha256 of the file bytes: same hash = same document',
  text               STRING     COMMENT 'whole file decoded as UTF-8',
  _ingested_at       TIMESTAMP
)
COMMENT 'Raw knowledge documents, one row per file. Append only.';
