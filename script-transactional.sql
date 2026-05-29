-- Index for the prepared statement getRepositoriesByLanguage in the transactional workload
CREATE INDEX idx_repository_languages_language_repo
    ON repository_languages (language_id, repository_id);

-- Index for the prepared statment getUser in the transactional workload
CREATE INDEX idx_users_username_covering
    ON users(username)
    INCLUDE (created_at, bio);

-- Index for the prepared statment getRepositoryPage in the transactional workload, specifically the sub query 6
CREATE INDEX idx_commit_repo_created_at_desc
    ON commit(repository_id, created_at DESC);

-- START (the next operations belong to the same logical block)
-- Simulation of an "materialized view" for the prepared statment getRepositoryPage in the transactional workload, specifically the sub query 4
CREATE UNLOGGED TABLE repository_commit_counts (
    repository_id bigint PRIMARY KEY,
    commits_count int
);

CREATE OR REPLACE FUNCTION inc_commit_count() RETURNS trigger AS $$
    BEGIN
    UPDATE repository_commit_counts
    SET commits_count = commits_count + 1
    WHERE repository_id = NEW.repository_id;

    RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;

    CREATE TRIGGER trg_commit_insert
    AFTER INSERT ON commit
    FOR EACH ROW EXECUTE FUNCTION inc_commit_count();

CREATE OR REPLACE FUNCTION dec_commit_count() RETURNS trigger AS $$
    BEGIN
    UPDATE repository_commit_counts
    SET commits_count = commits_count - 1
    WHERE repository_id = OLD.repository_id;

    RETURN OLD;
    END;
    $$ LANGUAGE plpgsql;

    CREATE TRIGGER trg_commit_delete
    AFTER DELETE ON commit
    FOR EACH ROW EXECUTE FUNCTION dec_commit_count();

TRUNCATE repository_commit_counts;
    INSERT INTO repository_commit_counts
    SELECT repository_id, count(*)
    FROM commit
    GROUP BY repository_id;
-- END

-- START (the next operations belong to the same logical block)
-- Simulation of an "materialized view" for the prepared statment getRepositoryPage in the transactional workload, specifically the sub query 5
CREATE UNLOGGED TABLE repository_star_counts (
    repository_id bigint PRIMARY KEY,
    stars_count int
);

CREATE OR REPLACE FUNCTION inc_star_count()
    RETURNS trigger AS $$
    BEGIN
        UPDATE repository_star_counts
        SET stars_count = stars_count + 1
        WHERE repository_id = NEW.repository_id;

        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;

    CREATE TRIGGER trg_star_insert
    AFTER INSERT ON star
    FOR EACH ROW
    EXECUTE FUNCTION inc_star_count();

CREATE OR REPLACE FUNCTION dec_star_count()
    RETURNS trigger AS $$
    BEGIN
        UPDATE repository_star_counts
        SET stars_count = stars_count - 1
        WHERE repository_id = OLD.repository_id;

        RETURN OLD;
    END;
    $$ LANGUAGE plpgsql;

    CREATE TRIGGER trg_star_delete
    AFTER DELETE ON star
    FOR EACH ROW
    EXECUTE FUNCTION dec_star_count();

TRUNCATE repository_star_counts;
    INSERT INTO repository_star_counts
    SELECT repository_id, COUNT(*)
    FROM star
    GROUP BY repository_id;
-- END

-- Index for the prepared statment searchRepositoryByDescription in the transactional workload
CREATE INDEX repository_description_idx
    ON repository
    USING GIN (to_tsvector('english', description));

-- Index for the prepared statment getUserRepositories in the transactional workload
CREATE INDEX idx_repository_owner_pushed_at
    ON repository (owner, pushed_at DESC);

-- Global configurations adjustment
ALTER SYSTEM SET shared_buffers = '1GB';
ALTER SYSTEM SET work_mem = '8MB';
ALTER SYSTEM SET max_wal_size = '3GB';
ALTER SYSTEM SET checkpoint_completion_target = 0.9;
ALTER SYSTEM SET synchronous_commit = on;
ALTER SYSTEM SET random_page_cost = 0.7;
-- Then, restart the Postgresql service
