WITH top_repos AS (
    SELECT
        r.id,
        r.owner || '/' || r.name AS full_name,
        COUNT(*) AS count
    FROM star s
    JOIN repository r ON r.id = s.repository_id
    WHERE s.starred_at >= DATE '2024-12-01'
      AND s.starred_at <  DATE '2025-01-01'
    GROUP BY r.id, r.owner, r.name
    ORDER BY count DESC
    LIMIT 25
    )
    SELECT
        t.id,
        t.full_name,
        l.languages,
        t.count
    FROM top_repos t
    LEFT JOIN LATERAL (
        SELECT (array_agg(l.name ORDER BY rl.size DESC))[1:3] AS languages
        FROM repository_languages rl
        JOIN language l ON l.id = rl.language_id
        WHERE rl.repository_id = t.id
    ) l ON true
    ORDER BY t.count DESC;