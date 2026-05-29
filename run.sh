#!/bin/bash

# 1. Ask for and validate workload type
while true; do
    read -p "Enter workload type (transactional/analytical): " workload
    # Check if input is exactly one of the allowed options
    if [[ "$workload" == "transactional" || "$workload" == "analytical" ]]; then
        break
    else
        echo "Error: Invalid input. Please choose 'transactional' or 'analytical'."
    fi
done

# 2. Ask for the tag
read -p "Enter tag for this run: " tag

# Basic validation to disallow empty tag
if [[ -z "$tag" ]]; then
    echo "Error: Tag cannot be empty."
    exit 1
fi

echo ""
echo "Starting benchmark with Workload: '$workload' and Tag: '$tag'"
echo "==========================================================="

# 3. Loop 5 iterations
for i in {1..5}; do
    echo "Running iteration $i of 5..."

    python3 regression_runner.py --tag "$tag" --clients 16 --runtime 180 --workload "$workload"

    # Check if the previous command failed
    if [ $? -ne 0 ]; then
        echo "Iteration $i failed. Aborting script."
        exit 1
    fi
    echo "Iteration $i completed."
    echo "----------------------------------------"
done

echo "All 5 iterations finished."
