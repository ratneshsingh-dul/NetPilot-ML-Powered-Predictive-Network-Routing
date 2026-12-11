"""Translate a scenario plan into deterministic lab traffic phases."""
import random


def build_phases(scenario, seed, duration, bandwidth):
    profiles = {
        "gradual": (0.25, 0.60, 0.95, 1.35),
        "burst": (0.30, 1.45, 0.30, 1.45),
        "mixed": (0.55, 0.70, 0.55, 0.70),
        "shifting_bottleneck": (0.80, 0.80, 0.80, 0.80),
    }
    if not isinstance(scenario, str) or scenario not in profiles:
        raise ValueError(f"unknown traffic scenario: {scenario}")
    if type(duration) is not int or not 8 <= duration <= 3600:
        raise ValueError("run duration must be an integer from 8 to 3600 seconds")
    if type(seed) is not int:
        raise ValueError("traffic_seed must be an integer")
    if not 0 < bandwidth <= 1000:
        raise ValueError("traffic runs require bandwidth in (0, 1000] Mbit/s")
    rng = random.Random(seed)
    seconds, remainder = divmod(duration, 4)
    return [
        {
            "duration_seconds": seconds + (index < remainder),
            "udp_bits_per_second": max(1, round(bandwidth * 1_000_000 * rate * rng.uniform(0.95, 1.05))),
            "tcp_seconds": min(3, seconds // 2) if scenario == "mixed" else 0,
            "bottleneck_path": ("a", "b")[index % 2] if scenario == "shifting_bottleneck" else None,
        }
        for index, rate in enumerate(profiles[scenario])
    ]


def select_run(plan, run_id):
    if not isinstance(plan, dict) or plan.get("schema_version") != 1:
        raise ValueError("expected a schema version 1 scenario plan")
    runs = plan.get("runs")
    if not isinstance(runs, list) or any(not isinstance(run, dict) for run in runs):
        raise ValueError("the plan must contain a list of runs")
    matches = [run for run in runs if run.get("run_id") == run_id]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one entry for run ID {run_id}")
    return matches[0]
