import subprocess
import unittest
from unittest.mock import Mock

from network.telemetry import PhaseSampler


class PhaseSamplerTests(unittest.TestCase):
    def test_rates_use_actual_interval_and_branch_capacity(self):
        clocks = iter([100, 100.5])
        wall_clocks = iter([1000, 1000.5])
        values = iter([
            {"tx_bytes": 100, "tx_packets": 5, "tx_dropped": 1},
            {"tx_bytes": 200, "tx_packets": 10, "tx_dropped": 5},
            {"tx_bytes": 625100, "tx_packets": 505, "tx_dropped": 2},
            {"tx_bytes": 100, "tx_packets": 2, "tx_dropped": 0},
        ])
        sampler = PhaseSampler({"a": "eth1", "b": "eth2"}, {"a": 10, "b": 5.5}, 0.5,
                               read=lambda _: next(values), clock=lambda: next(clocks),
                               wall_clock=lambda: next(wall_clocks))
        sampler.record()
        a, b = sampler.samples
        self.assertEqual(a["timestamp_unix"], 1000.5)
        self.assertEqual(a["interval_seconds"], 0.5)
        self.assertEqual(a["tx_bits_per_second"], 10_000_000)
        self.assertEqual(a["utilization"], 1)
        self.assertEqual(a["interface_tx_drops"], 1)
        self.assertIsNone(b["utilization"])

    def test_samples_while_client_is_still_running(self):
        now = 0
        process = Mock()
        calls = []

        def wait(timeout):
            nonlocal now
            calls.append(timeout)
            now += timeout
            if len(calls) == 1:
                raise subprocess.TimeoutExpired("iperf3", timeout)
            return 0

        process.wait.side_effect = wait
        sampler = PhaseSampler({"a": "eth1"}, {"a": 10}, 0.5,
                               read=lambda _: dict(tx_bytes=int(now * 1000),
                                                   tx_packets=int(now * 10), tx_dropped=0),
                               clock=lambda: now, wall_clock=lambda: 1000 + now)
        self.assertEqual(sampler.wait(process, 3), 0)
        self.assertEqual(calls, [0.5, 0.5])
        self.assertEqual(sampler.samples[0]["tx_bits_per_second"], 8000)
