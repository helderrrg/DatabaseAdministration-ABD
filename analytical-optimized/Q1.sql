WITH filtered AS (
    SELECT
        t.repository_id,
        t.ticket_id,
        t.created_by,
        t.type,
        t.title,
        t.closed_at - t.opened_at AS time_to_close
    FROM ticket t
    JOIN repository r ON r.id = t.repository_id
    WHERE status IN ('merged','closed')
      AND length(data) > 300
      AND (title || data) LIKE '%perf%'
      AND NOT r.is_archived
      AND r.owner <> t.created_by
    ),
    ranked AS (
        SELECT *,
               row_number() OVER (
                   PARTITION BY type
                   ORDER BY time_to_close DESC
               ) AS rn
        FROM filtered
    )
    SELECT repository_id, ticket_id, created_by, type, title, time_to_close
    FROM ranked
    WHERE rn <= 100
    ORDER BY type, time_to_close DESC;