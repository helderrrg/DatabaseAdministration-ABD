SELECT interval, event, SUM(count) AS total_count
FROM (
    SELECT
        date_bin('15 minutes', created_at, '2009-01-01') AS interval,
        'commit' AS event,
        count(*) AS count
    FROM commit
    WHERE created_at BETWEEN '2022-01-01' AND '2025-01-01'
    GROUP BY 1, 2
    UNION ALL
    SELECT
        date_bin('15 minutes', opened_at, '2009-01-01'),
        'ticket_opened',
        count(*)
    FROM ticket
    WHERE opened_at BETWEEN '2022-01-01' AND '2025-01-01'
    GROUP BY 1, 2
    UNION ALL
    SELECT
        date_bin('15 minutes', closed_at, '2009-01-01'),
        'ticket_closed',
        count(*)
    FROM ticket
    WHERE closed_at IS NOT NULL
        AND closed_at BETWEEN '2022-01-01' AND '2025-01-01'
    GROUP BY 1, 2
    UNION ALL
    SELECT
        date_bin('15 minutes', created_at, '2009-01-01'),
        'repository',
        count(*)
    FROM repository
    WHERE created_at BETWEEN '2022-01-01' AND '2025-01-01'
    GROUP BY 1, 2
    UNION ALL
    SELECT
        date_bin('15 minutes', created_at, '2009-01-01'),
        'user',
        count(*)
    FROM users
    WHERE created_at BETWEEN '2022-01-01' AND '2025-01-01'
    GROUP BY 1, 2
    UNION ALL
    SELECT
        date_bin('15 minutes', starred_at, '2009-01-01'),
        'star',
        count(*)
    FROM star
    WHERE starred_at BETWEEN '2022-01-01' AND '2025-01-01'
    GROUP BY 1, 2
) t
GROUP BY 1, 2
ORDER BY 1, 2;