# GitBench

## Load Data

- Download the dataset (https://storage.googleapis.com/abd_data/gitbench_data.zip) and extract it.

- Install the requirements:
  - With `pip`:
    ```shell
    pip3 install -r db/requirements.txt
    ```

- Create a PostgreSQL database to store the data.

- Load PostgreSQL:
    ```shell
    # replace 'HOST', 'PORT', 'DBNAME', 'USER', and 'PASSWORD' with the
    # respective connection variables.
    python3 db/load.py --data data -H HOST -P PORT -d DBNAME -u USER -p PASSWORD
    ```

- Load DuckDB:
    ```shell
    python3 db/load_duckdb.py --data data
    # database will be stored at 'git.db'
    ```


## Transactional workload (Java 25)

- Install:
```shell
cd transactional
mvn package
```

- Run:
```shell
# replace the connection, warmup, runtime, and client variables with the respective values
java -jar target/transactional-1.0-SNAPSHOT.jar -d jdbc:postgresql://HOST:PORT/DBNAME -U USER -P PASSWORD -W WARMUP -R RUNTIME -c CLIENTS
# E.g.:
java -jar target/transactional-1.0-SNAPSHOT.jar -d jdbc:postgresql://localhost:5432/git -U postgres -P postgres -W 15 -R 180 -c 16
```


## Analytical workloads

The analytical queries can be found in the `analytical` folder.


## Usage

### Local machine
```
# Copy the required files to the GCE instance
scp setup.sh <SSH_NAME>@<GCE_MACHINE_IP>:group-1/
scp run.sh <SSH_NAME>@<GCE_MACHINE_IP>:group-1/
scp regression_runner.py <SSH_NAME>@<GCE_MACHINE_IP>:group-1/
scp overview.py <SSH_NAME>@<GCE_MACHINE_IP>:group-1/
```

### GCE instance
```
# Make the setup script executable and run it
chmod +x setup.sh
sudo ./setup.sh

# Activate the virtual environment
source /opt/benchmark-venv/bin/activate

# Make the run script executable and execute it
chmod +x run.sh
./run.sh

# Follow the on-screen instructions
```

## Files added

- `setup.sh`: Script to set up the environment on the GCE instance.
- `run.sh`: Script to run the benchmark on the GCE instance.
- `regression_runner.py`: Python script to support the benchmark run.
- `overview.py`: Python script to summarize the benchmark results.
- `script-transactional.sql`: SQL script with final solution for transactional workload.
- `script-analytical.sql`: SQL script with final solution for analytical workload.
- `global-final-results/`: Directory to store the final benchmark results.
- `analytical-optimized/`: Directory to present optimized analytical queries.

## Files modified

- `transactional/src/main/java/Workload.java`: Modified to support the new adaptions to the sql in the transactional workload.
- `README.md`: The current file.
