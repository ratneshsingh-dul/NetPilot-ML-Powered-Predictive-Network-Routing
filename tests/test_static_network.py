import unittest
from unittest.mock import MagicMock, patch

from network.static_forwarding import install_path
from network.topology import PATHS


class StaticNetworkTests(unittest.TestCase):
    @patch("network.static_forwarding.subprocess.run")
    def test_installs_bidirectional_rules_only_on_selected_path(self, run):
        net = MagicMock()
        shared, a, b, destination = (MagicMock() for _ in range(4))
        net.get.side_effect = {"h1": "h1", "s1": shared, "s2": a,
                               "s3": b, "s4": destination, "h2": "h2"}.__getitem__
        for switch in (shared, a, b, destination):
            switch.connectionsTo.side_effect = lambda neighbor: [(neighbor, None)]
        shared.ports = {"h1": 1, a: 2, b: 3}
        a.ports = {shared: 1, destination: 2}
        b.ports = {shared: 1, destination: 2}
        destination.ports = {a: 1, b: 2, "h2": 3}

        for name, middle, first_output in (("a", "s2", 2), ("b", "s3", 3)):
            with self.subTest(path=name):
                run.reset_mock()
                install_path(net, PATHS[name])
                self.assertEqual(
                    [entry.args[0][4] for entry in run.call_args_list],
                    ["s1", middle, "s4"],
                )
                ingress_rules = set(run.call_args_list[0].kwargs["input"].splitlines())
                self.assertEqual(ingress_rules, {
                    f"priority=100,arp,in_port=1,actions=output:{first_output}",
                    f"priority=100,ip,in_port=1,actions=output:{first_output}",
                    f"priority=100,arp,in_port={first_output},actions=output:1",
                    f"priority=100,ip,in_port={first_output},actions=output:1",
                })
