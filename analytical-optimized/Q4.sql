SELECT r.id,
       r.owner || '/' || r.name,
       r.description
    FROM star s1
    JOIN star s2
      ON s1.repository_id = s2.repository_id
     AND s1.username <> s2.username
    JOIN star s3
      ON s3.username = s2.username
    JOIN repository r
      ON r.id = s3.repository_id
    WHERE s1.username = 'christopherharmon25'
      AND NOT EXISTS (
            SELECT 1
            FROM star x
            WHERE x.username = 'christopherharmon25'
              AND x.repository_id = s3.repository_id
      )
    GROUP BY 1, 2, 3
    ORDER BY count(*) DESC
    LIMIT 25;