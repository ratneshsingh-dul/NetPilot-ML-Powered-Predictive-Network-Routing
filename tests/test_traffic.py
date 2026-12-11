import unittest
from unittest.mock import MagicMock

from network.traffic_profiles import build_phases, select_run
from network.traffic_runner import execute_phase
from tools.scenario_plan import generate_plan


class TrafficTests(unittest.TestCase):
    def test_plan_replay_preserves_durations_seed_and_capacity_changes(self):
        run = select_run(generate_plan(42, 4), 4)
        args = (run["scenario"], run["traffic_seed"], 61, 10)
        phases = build_phases(*args)
        self.assertEqual(phases, build_phases(*args))
        self.assertEqual(sum(phase["duration_seconds"] for phase in phases), 61)
        self.assertEqual([phase["bottleneck_path"] for phase in phases], ["a", "b", "a", "b"])
        self.assertTrue(all(5_500_000 < p["udp_bits_per_second"] < 10_000_000 for p in phases))

    def test_mixed_phase_starts_both_clients_before_waiting(self):
        host = MagicMock()
        commands = []

        def start(command, stdout, stderr):
            commands.append(command)
            stdout.write(b'{"end": {}}')
            process = MagicMock()
            process.wait.side_effect = lambda **kwargs: self.assertEqual(len(commands), 2) or 0
            return process

        host.popen.side_effect = start
        phase = build_phases("mixed", 42, 8, 10)[0]
        self.assertEqual(set(execute_phase(host, "10.0.0.2", phase)), {"udp", "tcp"})
        self.assertIn("-u", commands[0])
        self.assertNotIn("-u", commands[1])
        self.assertNotEqual(commands[0][commands[0].index("-p") + 1],
                            commands[1][commands[1].index("-p") + 1])
