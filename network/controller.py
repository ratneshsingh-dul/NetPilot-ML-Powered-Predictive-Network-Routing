"""Proactive OpenFlow 1.3 forwarding for the NetPilot Mininet lab."""
import os

from os_ken.base import app_manager
from os_ken.controller import ofp_event
from os_ken.controller.handler import CONFIG_DISPATCHER, set_ev_cls
from os_ken.ofproto import ofproto_v1_3

from network.topology import PATHS, SWITCH_PORTS


class NetPilotController(app_manager.OSKenApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.path_name = os.environ.get("NETPILOT_PATH", "a")
        if self.path_name not in PATHS:
            raise ValueError("NETPILOT_PATH must be a or b")

        path = PATHS[self.path_name]
        self.path_ports = {
            int(switch[1:]): (SWITCH_PORTS[switch, previous], SWITCH_PORTS[switch, following])
            for previous, switch, following in zip(path, path[1:], path[2:])
        }

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features(self, event):
        datapath = event.msg.datapath
        ports = self.path_ports.get(datapath.id)
        if ports is None:
            self.logger.info("Switch %s has no forwarding role on path %s",
                             datapath.id, self.path_name.upper())
            return

        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto
        left, right = ports
        for ingress, egress in ((left, right), (right, left)):
            for eth_type in (0x0806, 0x0800):
                match = parser.OFPMatch(in_port=ingress, eth_type=eth_type)
                instruction = parser.OFPInstructionActions(
                    ofproto.OFPIT_APPLY_ACTIONS, [parser.OFPActionOutput(egress)]
                )
                datapath.send_msg(parser.OFPFlowMod(
                    datapath=datapath, priority=100, match=match,
                    instructions=[instruction],
                ))
        self.logger.info("Sent IPv4 and ARP rules to switch %s for path %s",
                         datapath.id, self.path_name.upper())
