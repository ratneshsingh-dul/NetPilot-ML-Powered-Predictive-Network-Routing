#!/usr/bin/env python3
"""Start a two-path OpenFlow lab with static forwarding or a remote controller."""
import argparse
import math
from pathlib import Path

if __package__:
    from .static_forwarding import install_path
else:
    from static_forwarding import install_path


PATHS = {
    "a": ("h1", "s1", "s2", "s4", "h2"),
    "b": ("h1", "s1", "s3", "s4", "h2"),
}
CORE_LINKS = (("s1", "s2"), ("s2", "s4"), ("s1", "s3"), ("s3", "s4"))
ACCESS_LINKS = (("h1", "s1"), ("s4", "h2"))


def tx_packets(net, next_switch):
    edge = net.get("s1")
    interface, _ = edge.connectionsTo(net.get(next_switch))[0]
    counter = Path("/sys/class/net") / interface.name / "statistics" / "tx_packets"
    return int(counter.read_text())


def smoke_test(net, path):
    selected = PATHS[path][2]
    alternate = PATHS["b" if path == "a" else "a"][2]
    before = {name: tx_packets(net, name) for name in (selected, alternate)}

    h1, h2 = net.get("h1", "h2")
    stdout, stderr, status = h1.pexec(["ping", "-n", "-c", "3", "-W", "2", "-w", "10", h2.IP()])
    print(stdout, end="")
    if status:
        raise SystemExit(f"Path {path.upper()} ping failed: {stderr.strip()}")

    selected_delta = tx_packets(net, selected) - before[selected]
    alternate_delta = tx_packets(net, alternate) - before[alternate]
    if selected_delta < 3 or alternate_delta:
        raise SystemExit(
            f"Unexpected egress counters: {selected} +{selected_delta}, "
            f"{alternate} +{alternate_delta}"
        )
    print(f"Path {path.upper()} passed: {selected} +{selected_delta}, {alternate} +0 packets")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controller-ip", help="Enable a remote controller at this address")
    parser.add_argument("--controller-port", type=int, default=6653)
    parser.add_argument("--bandwidth", type=float, default=10.0, help="Core link bandwidth in Mbit/s")
    parser.add_argument("--path", choices=PATHS, help="Static path (default: a)")
    parser.add_argument("--smoke", action="store_true", help="Check ping and egress, then exit")
    args = parser.parse_args()
    if not math.isfinite(args.bandwidth) or args.bandwidth <= 0:
        parser.error("--bandwidth must be finite and positive")
    if args.controller_ip and (args.path or args.smoke):
        parser.error("--path and --smoke require static mode")
    path = args.path or "a"

    from mininet.cli import CLI
    from mininet.link import TCLink
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.node import OVSSwitch, RemoteController

    setLogLevel("info")
    net = Mininet(controller=None, switch=OVSSwitch, link=TCLink, autoSetMacs=True)
    try:
        if args.controller_ip:
            net.addController("c0", controller=RemoteController,
                              ip=args.controller_ip, port=args.controller_port)
        net.addHost("h1", ip="10.0.0.1/24")
        net.addHost("h2", ip="10.0.0.2/24")
        for name in ("s1", "s2", "s3", "s4"):
            net.addSwitch(name, protocols="OpenFlow13", failMode="secure")
        for left, right in CORE_LINKS:
            net.addLink(net.get(left), net.get(right), bw=args.bandwidth)
        for left, right in ACCESS_LINKS:
            net.addLink(net.get(left), net.get(right))
        net.start()

        if not args.controller_ip:
            install_path(net, PATHS[path])
            print(f"Path {path.upper()}: {' -> '.join(PATHS[path])}")
        if args.smoke:
            smoke_test(net, path)
        else:
            CLI(net)
    finally:
        net.stop()


if __name__ == "__main__":
    main()
