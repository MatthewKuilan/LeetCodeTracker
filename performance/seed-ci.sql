-- Synthetic catalog for the disposable CI stack only.
INSERT INTO problems (title, difficulty, external_url)
SELECT 'Sum example ' || n,
       (ARRAY['Easy', 'Medium', 'Hard'])[1 + n % 3],
       'https://example.test/problems/' || n
FROM generate_series(1, 300) AS n;

INSERT INTO topics (name)
SELECT 'Example topic ' || n FROM generate_series(1, 10) AS n;

INSERT INTO problem_topics (problem_id, topic_id)
SELECT p.id, t.id
FROM problems p
JOIN topics t ON t.name = 'Example topic ' || (1 + p.id % 10)
WHERE p.title LIKE 'Sum example %';
