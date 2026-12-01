CREATE TABLE IF NOT EXISTS chunks (
    chunk_id text NOT NULL,
    source text NOT NULL,
    source_type text NOT NULL,
    title text NOT NULL,
    chunk_index integer NOT NULL,
    content text NOT NULL,
    embedding public.vector(768) NOT NULL,
    embedding_model text NOT NULL,
    dimensions integer NOT NULL CHECK (dimensions = 768),
    created_at text NOT NULL,
    PRIMARY KEY (chunk_id, embedding_model)
);
CREATE INDEX IF NOT EXISTS chunks_by_model_source ON chunks(embedding_model, source_type);
