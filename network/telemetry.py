"""Sample forward-link counters inside the Linux Mininet lab."""
import subprocess
import time
from pathlib import Path


COUNTERS = ("tx_bytes", "tx_packets", "tx_dropped")


def read_link_counters(interface):
    base = Path("/sys/class/net") / interface / "statistics"
    return {name: int((base / name).read_text()) for name in COUNTERS}


class PhaseSampler:
    """Measure counter deltas on each branch during one traffic phase."""

    def __init__(self, links, capacity, interval, read=read_link_counters,
                 clock=time.monotonic, wall_clock=time.time):
        self.links = links
        self.capacity = capacity
        self.interval = interval
        self.read = read
        self.clock = clock
        self.wall_clock = wall_clock
        self.samples = []
        self.previous = self.snapshot()
        self.started = self.previous[0]

    def snapshot(self):
        counters = {path: self.read(interface) for path, interface in self.links.items()}
        return self.clock(), self.wall_clock(), counters

    def record(self):
        now, wall, counters = self.snapshot()
        previous, _, before = self.previous
        elapsed = now - previous
        if elapsed <= 0:
            return

        for path, current in counters.items():
            delta = {key: current[key] - before[path][key] for key in COUNTERS}
            valid = all(value >= 0 for value in delta.values())
            bits_per_second = 8 * delta["tx_bytes"] / elapsed if valid else None
            self.samples.append({
                "path": path,
                "interface": self.links[path],
                "timestamp_unix": wall,
                "phase_elapsed_seconds": now - self.started,
                "interval_seconds": elapsed,
                "configured_capacity_mbps": self.capacity[path],
                "tx_bits_per_second": bits_per_second,
                "tx_packets": delta["tx_packets"] if valid else None,
                "interface_tx_drops": delta["tx_dropped"] if valid else None,
                "utilization": bits_per_second / (self.capacity[path] * 1_000_000)
                if valid else None,
            })
        self.previous = now, wall, counters

    def wait(self, process, deadline):
        while True:
            now = self.clock()
            remaining = deadline - now
            if remaining <= 0:
                return process.wait(timeout=0)
            until_sample = self.previous[0] + self.interval - now
            if until_sample <= 0:
                self.record()
                continue
            try:
                return process.wait(timeout=min(remaining, until_sample))
            except subprocess.TimeoutExpired:
                if self.clock() >= deadline:
                    raise
