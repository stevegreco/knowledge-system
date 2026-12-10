-- Toy pgvector demo: 3-dimensional vectors you can reason about by hand.
-- Run with: docker compose exec -T db psql -U knowledge -d knowledge < sql/toy_vectors.sql

CREATE EXTENSION IF NOT EXISTS vector;

DROP TABLE IF EXISTS toy;
CREATE TABLE toy (name text, v vector(3));
INSERT INTO toy VALUES
  ('east',       '[1, 0, 0]'),
  ('east-far',   '[10, 0, 0]'),   -- same direction as east, much longer
  ('north',      '[0, 1, 0]'),
  ('north-east', '[1, 1, 0]'),
  ('up',         '[0, 0, 1]');

-- <-> is L2 (straight-line) distance; <=> is cosine distance (1 - cosine similarity).
-- Compare the two rankings: east-far is far away by L2 but identical in direction by cosine.
SELECT name, round((v <-> '[1, 0.2, 0]')::numeric, 3) AS l2,
             round((v <=> '[1, 0.2, 0]')::numeric, 3) AS cosine
FROM toy
ORDER BY v <-> '[1, 0.2, 0]';

SELECT name, round((v <=> '[1, 0.2, 0]')::numeric, 3) AS cosine
FROM toy
ORDER BY v <=> '[1, 0.2, 0]';
