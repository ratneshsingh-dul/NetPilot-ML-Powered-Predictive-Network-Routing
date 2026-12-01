#!/usr/bin/env python3
"""Generate a reproducible, controller-independent traffic experiment plan."""
import argparse
import json
import random


def generate_plan(seed, count):
    if count < 1:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    scenarios = ["gradual", "burst", "mixed", "shifting_bottleneck"]
    runs = []
    for index in range(count):
        runs.append({"run_id": index + 1, "scenario": scenarios[index % len(scenarios)],
                     "traffic_seed": rng.randrange(2**31), "duration_seconds": 60})
    return {"schema_version": 1, "seed": seed, "runs": runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=12)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")
    print(json.dumps(generate_plan(args.seed, args.count), indent=2))


if __name__ == "__main__":
    main()
