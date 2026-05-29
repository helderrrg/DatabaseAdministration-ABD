-- Query 1

-- Enable the pg_trgm extension for trigram indexing
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Create trigram index on ticket title and data for tickets with status 'open'
CREATE INDEX idx_ticket_title_data_trgm_partial
    ON ticket
    USING gin ((title || data) gin_trgm_ops)
    WHERE status IN ('merged','closed')
    AND length(data) > 300;

-- Query 2

-- Create combined index on star table for repository_id and starred_at
CREATE INDEX idx_star_repoid_starredat
    ON star (repository_id, starred_at);

-- Query 3

-- Create index on commit table for created_at column
CREATE INDEX idx_commit_created_at ON commit(created_at);

-- Create index on commit table for repository_id and created_at descending
CREATE INDEX idx_ticket_opened_at ON ticket(opened_at);

-- Create index on ticket table for closed_at column
CREATE INDEX idx_ticket_closed_at ON ticket(closed_at);

-- Create index on repository table for created_at column
CREATE INDEX idx_repository_created_at ON repository(created_at);

-- Create index on users table for created_at column
CREATE INDEX idx_users_created_at ON users(created_at);

-- Create index on star table for starred_at column
CREATE INDEX idx_star_starred_at ON star(starred_at);

-- Query 4

-- Create combined index on star table for username and repository_id
CREATE INDEX idx_star_username_repository
    ON star (username, repository_id);