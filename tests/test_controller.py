import unittest
from unittest.mock import MagicMock

from network.topology import PATHS, SWITCH_PORTS

try:
    import os_ken
except ModuleNotFoundError:
    os_ken = None


class PortMapTests(unittest.TestCase):
    def test_paths_use_distinct_and_unambiguous_switch_ports(self):
        self.assertEqual(SWITCH_PORTS["s1", "s2"], 1)
        self.assertEqual(SWITCH_PORTS["s1", "s3"], 2)
        self.assertEqual(len(set((switch, port) for (switch, _), port in SWITCH_PORTS.items())),
                         len(SWITCH_PORTS))
        for path in PATHS.values():
            for left, switch, right in zip(path, path[1:], path[2:]):
                self.assertNotEqual(SWITCH_PORTS[switch, left], SWITCH_PORTS[switch, right])


@unittest.skipIf(os_ken is None, "OS-Ken is optional for the static lab")
class ControllerTests(unittest.TestCase):
    def test_installs_bidirectional_rules_on_selected_branch_only(self):
        from unittest.mock import call, patch
        from network.controller import NetPilotController

        for path, selected, unselected, output in (("a", 2, 3, 1), ("b", 3, 2, 2)):
            with self.subTest(path=path), patch.dict("os.environ", NETPILOT_PATH=path):
                controller = NetPilotController()
                self.assertIn(selected, controller.path_ports)
                edge = MagicMock()
                edge.msg.datapath.id = 1
                controller.switch_features(edge)
                datapath = edge.msg.datapath
                self.assertEqual(datapath.ofproto_parser.OFPMatch.call_args_list, [
                    call(in_port=3, eth_type=0x0806),
                    call(in_port=3, eth_type=0x0800),
                    call(in_port=output, eth_type=0x0806),
                    call(in_port=output, eth_type=0x0800),
                ])
                self.assertEqual(datapath.send_msg.call_count, 4)
                idle = MagicMock()
                idle.msg.datapath.id = unselected
                controller.switch_features(idle)
                idle.msg.datapath.send_msg.assert_not_called()
