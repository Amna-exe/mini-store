#!/bin/bash
# Usage: ./load-tests/run.sh <name> <users> [duration]
# Example: ./load-tests/run.sh normal 5 3m
set -eu
name=$1 users=$2 duration=${3:-3m}
cd "$(dirname "$0")"
mkdir -p results
docker run --rm --network host --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$PWD:/load" -w /load locustio/locust \
    -f locustfile.py --headless --only-summary \
    --host http://localhost:30080 --users "$users" --spawn-rate 5 --run-time "$duration" \
    --csv "results/$name" --html "results/$name.html"
