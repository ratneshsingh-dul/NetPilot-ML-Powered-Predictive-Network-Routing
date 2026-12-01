#!/usr/bin/env python3
"""Start a two-path OpenFlow testbed with an external SDN controller."""
import argparse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controller-ip", default="127.0.0.1")
    parser.add_argument("--controller-port", type=int, default=6653)
    parser.add_argument("--bandwidth", type=float, default=10.0, help="Link bandwidth in Mbit/s")
    args = parser.parse_args()
    if args.bandwidth <= 0:
        parser.error("--bandwidth must be positive")

    # Import here so argument validation works on systems without Mininet.
    from mininet.cli import CLI
    from mininet.link import TCLink
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.node import OVSSwitch, RemoteController

    setLogLevel("info")
    net = Mininet(controller=None, switch=OVSSwitch, link=TCLink, autoSetMacs=True)
    net.addController("c0", controller=RemoteController, ip=args.controller_ip, port=args.controller_port)
    client = net.addHost("h1", ip="10.0.0.1/24")
    server = net.addHost("h2", ip="10.0.0.2/24")
    switches = [net.addSwitch(name, protocols="OpenFlow13") for name in ("s1", "s2", "s3", "s4")]
    s1, s2, s3, s4 = switches
    for left, right in ((client, s1), (s1, s2), (s2, s4), (s1, s3), (s3, s4), (s4, server)):
        net.addLink(left, right, bw=args.bandwidth)
    try:
        net.start()
        print("Two paths: h1-s1-s2-s4-h2 and h1-s1-s3-s4-h2")
        print("A loop-aware controller must install forwarding rules before testing connectivity.")
        CLI(net)
    finally:
        net.stop()


if __name__ == "__main__":
    main()
