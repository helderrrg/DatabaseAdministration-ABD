import os
import time
import subprocess
import psutil
import csv
import argparse
import psycopg2
import threading
import shutil
from datetime import datetime

# --- CONFIGURATION ---
# Adjust if necessary
DB_CONFIG = {"host": "localhost", "database": "git", "user": "postgres", "password": "postgres"}
JAR_PATH = "./transactional/target/transactional-1.0-SNAPSHOT.jar"
RESULTS_DIR = "./experiments"

# Analytical queries to test
ANALYTICAL_QUERIES = {
    "Q1": """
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
""",
    "Q2": """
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
""",
    "Q3": """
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
""",
    "Q4": """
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
"""
}

def ensure_dir(path):
    if not os.path.exists(path): os.makedirs(path)

def get_current_postgres_log():
    """Asks Postgres where it is currently writing the log."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        # Force rotation to ensure we start in a clean file or know which one it is
        cur.execute("SELECT pg_rotate_logfile();")
        # Give time for the file system to update
        time.sleep(1)
        cur.execute("SELECT pg_current_logfile();")
        log_rel_path = cur.fetchone()[0]
        conn.close()

        # The returned path is relative to data_directory (e.g., pg_log/postgresql-...)
        # Assuming standard Debian/Ubuntu installation, we need the absolute path.
        # Trick: let's assume it is in /var/lib/postgresql/18/main/ if it is relative
        if not log_rel_path.startswith("/"):
            return os.path.join("/var/lib/postgresql/18/main", log_rel_path)
        return log_rel_path
    except Exception as e:
        print(f"⚠️  Warning: Could not detect Postgres log via SQL: {e}")
        return None

def system_monitor(output_file, stop_event):
    """Thread that records CPU/RAM/Disk every second."""
    with open(output_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "seconds", "cpu_usr", "cpu_iowait", "ram_pct", "disk_read_mb", "disk_write_mb"])

        start_time = time.time()
        p = psutil.Process()

        while not stop_event.is_set():
            now = time.time()
            elapsed = now - start_time

            # System Metrics
            cpu = psutil.cpu_times_percent(interval=1)
            ram = psutil.virtual_memory().percent
            io = psutil.disk_io_counters()

            # Write to CSV
            writer.writerow([
                datetime.now().strftime("%H:%M:%S"),
                round(elapsed, 2),
                cpu.user,
                cpu.iowait,
                ram,
                round(io.read_bytes / 1024 / 1024, 2),
                round(io.write_bytes / 1024 / 1024, 2)
            ])

def run_benchmark(tag, clients, runtime, warmup, workload):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(RESULTS_DIR, f"{timestamp}_{tag}")
    ensure_dir(run_dir)

    print(f"\n🚀 STARTING RUN: {tag} (workload={workload})")
    print(f"📂 Folder: {run_dir}")

    # 1. Identify Initial Log (for later analysis)
    print("Logs: Rotating Postgres logs...")
    log_file_path = get_current_postgres_log()
    print(f"Logs: The test will be recorded in: {log_file_path}")

    # 2. Start Monitoring
    print("Monitor: Starting probes...")
    stop_monitor = threading.Event()
    monitor_thread = threading.Thread(target=system_monitor, args=(os.path.join(run_dir, "system_metrics.csv"), stop_monitor))
    monitor_thread.start()

    # 3. Execute Transactional Load (Java) if requested
    if workload == "transactional":
        print(f"Workload: Transactional ({clients} clients, {runtime}s)...")
        cmd = [
            "java", "-jar", JAR_PATH,
            "--database", f"jdbc:postgresql://{DB_CONFIG['host']}/{DB_CONFIG['database']}",
            "--user", DB_CONFIG['user'], "--password", DB_CONFIG['password'],
            "--clients", str(clients), "--runtime", str(runtime), "--warmup", str(warmup)
        ]

        with open(os.path.join(run_dir, "transactional_output.log"), "w") as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)

    # 4. Execute Analytical Load if requested
    if workload == "analytical":
        print("Workload: Analytical...")
        ana_results = []
        try:
            conn = psycopg2.connect(**DB_CONFIG)
            cur = conn.cursor()
            for q_name, sql in ANALYTICAL_QUERIES.items():
                times = []
                for _ in range(1):
                    t0 = time.time()
                    cur.execute(sql)
                    cur.fetchall()
                    times.append((time.time() - t0) * 1000)
                avg_time = sum(times) / len(times)
                ana_results.append(f"{q_name},{avg_time:.2f}")
            conn.close()
        except Exception as e:
            print(f"Analytical error: {e}")

        with open(os.path.join(run_dir, "analytical_results.csv"), "w") as f:
            f.write("query,time_ms\n")
            f.write("\n".join(ana_results))

    # 5. Stop Monitoring
    stop_monitor.set()
    monitor_thread.join()

    # 6. Generate PGBadger Report and Copy Logs
    print("Report: Attempting to copy logs and generate HTML...")

    if log_file_path:
        # Define destination in the experiment folder
        local_log = os.path.join(run_dir, "postgres_raw.log")
        html_output = os.path.join(run_dir, "pgbadger_report.html")

        print(f"   -> Source (Postgres): {log_file_path}")
        print(f"   -> Destination (Local):   {local_log}")

        try:
            # 1. Copy with SUDO (Bypass read permissions of user 'pedro')
            subprocess.run(["sudo", "cp", log_file_path, local_log], check=True)

            # 2. Change copy permissions so current user can read it
            subprocess.run(["sudo", "chmod", "644", local_log], check=True)
            subprocess.run(["sudo", "chown", f"{os.getuid()}:{os.getgid()}", local_log], check=True)

            # 3. Generate PGBadger report (now we can read the local file)
            print("   -> Executing pgbadger...")
            subprocess.run([
                "pgbadger", local_log,
                "-o", html_output,
                "--prefix", '%t [%p]: user=%u,db=%d,app=%a,client=%h '
            ])

            if os.path.exists(html_output):
                print(f"✅ Report successfully generated: {html_output}")
            else:
                print("⚠️ PGBadger ran but did not generate HTML. Check if log_line_prefix in postgresql.conf matches the script.")

        except subprocess.CalledProcessError as e:
            print(f"❌ Critical error copying log: {e}")
            print("   TIP: The script needs to run 'sudo cp' without password or you must enter the password in the terminal.")
    else:
        print("❌ Error: No Postgres log path detected.")

    print("🏁 Done.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True, help="Experiment name (e.g., no_indexes)")
    parser.add_argument("--clients", type=int, default=16)
    parser.add_argument("--runtime", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--workload", choices=["transactional", "analytical"], default="transactional",
                        help="Which workload to run: 'transactional' or 'analytical'")
    args = parser.parse_args()

    run_benchmark(args.tag, args.clients, args.runtime, args.warmup, args.workload)
