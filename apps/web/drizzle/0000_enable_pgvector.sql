-- pgvector must exist before any vector(384) column or HNSW index is created.
CREATE EXTENSION IF NOT EXISTS vector;
