#!/bin/bash
set -e

# 1. Append configuration to postgresql.conf
CONF_FILE="/etc/postgresql/18/main/postgresql.conf"

cat >> "$CONF_FILE" << 'EOF'
# ==========================================
# CONFIGURATION FOR BENCHMARK AND PGBADGER
# ==========================================

# 1. Logging and Rotation
logging_collector = on
log_directory = 'pg_log'
log_filename = 'postgresql-%Y-%m-%d_%H%M%S.log'
log_file_mode = 0600
log_truncate_on_rotation = off
log_rotation_age = 1d
log_rotation_size = 0

# 2. Line Format (CRITICAL FOR PGBADGER)
# Do not change this, otherwise pgbadger won't be able to read the logs
log_line_prefix = '%t [%p]: user=%u,db=%d,app=%a,client=%h '
lc_messages = 'en_US.UTF-8'

# 3. What to capture (Mode: Capture EVERYTHING for debugging)
log_min_duration_statement = 0
log_checkpoints = on
log_connections = on
log_disconnections = on
log_lock_waits = on
log_temp_files = 0
log_autovacuum_min_duration = 0

# 4. Statistical Monitoring
track_io_timing = on
track_activities = on
track_counts = on
EOF

echo "Configuration appended to $CONF_FILE"

# 2. Restart PostgreSQL
echo "Restarting PostgreSQL..."
systemctl restart postgresql

# 3. Install prerequisites
echo "Installing prerequisites..."
apt-get update
apt-get install -y pgbadger python3-pip python3-venv sysstat

# 4. Create and activate virtual environment
echo "Creating Python virtual environment..."
VENV_PATH="/opt/benchmark-venv"

python3 -m venv "$VENV_PATH"

# Activate venv for this script run
source "$VENV_PATH/bin/activate"

echo "Virtual environment activated at $VENV_PATH"

# 5. Install Python packages inside the venv
pip install --upgrade pip
pip install psutil pandas matplotlib psycopg2-binary

# 6. Build Java project
echo "Building Java project..."
cd transactional
mvn clean package -DskipTests
cd ..

echo "Setup completed successfully."
echo "To use the environment later, run:"
echo "  source $VENV_PATH/bin/activate"
