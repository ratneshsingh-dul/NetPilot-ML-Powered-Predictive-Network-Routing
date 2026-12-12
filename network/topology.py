#!/usr/bin/env python3
"""Start a two-path OpenFlow lab with static forwarding or a remote controller."""
import argparse
import json
import math
import shutil
import socket
import time
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from .static_forwarding import install_path
    from .traffic_profiles import build_phases, select_run
    from .traffic_runner import execute_run
else:
    from static_forwarding import install_path
    from traffic_profiles import build_phases, select_run
    from traffic_runner import execute_run


PATHS = {
    "a": ("h1", "s1", "s2", "s4", "h2"),
    "b": ("h1", "s1", "s3", "s4", "h2"),
}
CORE_LINKS = (("s1", "s2"), ("s2", "s4"), ("s1", "s3"), ("s3", "s4"))
ACCESS_LINKS = (("h1", "s1"), ("s4", "h2"))
SWITCH_PORTS = {
    ("s1", "s2"): 1, ("s2", "s1"): 1,
    ("s2", "s4"): 2, ("s4", "s2"): 1,
    ("s1", "s3"): 2, ("s3", "s1"): 1,
    ("s3", "s4"): 2, ("s4", "s3"): 2,
    ("s1", "h1"): 3, ("s4", "h2"): 3,
}


def is_echo_request(frame, source, destination):
    if len(frame) < 42 or frame[12:14] != b"\x08\x00":
        return False
    ip = frame[14:]
    header_length = (ip[0] & 0x0f) * 4
    return (
        ip[0] >> 4 == 4
        and 20 <= header_length <= len(ip) - 8
        and ip[9] == socket.IPPROTO_ICMP
        and ip[12:16] == source
        and ip[16:20] == destination
        and ip[header_length:header_length + 2] == b"\x08\x00"
    )


def count_egress_requests(capture, source, destination):
    count = 0
    while True:
        try:
            frame, address = capture.recvfrom(2048)
        except BlockingIOError:
            return count
        if address[2] == socket.PACKET_OUTGOING and is_echo_request(frame, source, destination):
            count += 1


def smoke_test(net, path):
    selected = PATHS[path][2]
    alternate = PATHS["b" if path == "a" else "a"][2]
    h1, h2 = net.get("h1", "h2")
    source, destination = socket.inet_aton(h1.IP()), socket.inet_aton(h2.IP())
    edge = net.get("s1")

    with ExitStack() as stack:
        captures = {}
        for name in (selected, alternate):
            interface, _ = edge.connectionsTo(net.get(name))[0]
            # ETH_P_ALL is needed to see outgoing frames with Linux packet sockets.
            capture = stack.enter_context(socket.socket(
                socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003)
            ))
            capture.bind((interface.name, 0x0003))
            capture.setblocking(False)
            captures[name] = capture

        stdout, stderr, status = h1.pexec(
            ["ping", "-n", "-c", "3", "-W", "2", "-w", "10", h2.IP()]
        )
        print(stdout, end="")
        if status:
            raise SystemExit(f"Path {path.upper()} ping failed: {stderr.strip()}")

        counts = {name: count_egress_requests(capture, source, destination)
                  for name, capture in captures.items()}

    if counts[selected] != 3 or counts[alternate] != 0:
        raise SystemExit(
            f"Unexpected ICMP egress: {selected}={counts[selected]}, "
            f"{alternate}={counts[alternate]}"
        )
    print(f"Path {path.upper()} passed: {selected}=3, {alternate}=0 ICMP echo requests")


def wait_for_controller_forwarding(net):
    if not net.waitConnected(timeout=10):
        raise SystemExit("Timed out waiting for switches to connect to the controller")

    h1, h2 = net.get("h1", "h2")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        _, _, status = h1.pexec(["ping", "-n", "-c", "1", "-w", "1", h2.IP()])
        if status == 0:
            return
        time.sleep(0.2)
    raise SystemExit("The controller connected, but host connectivity did not become ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controller-ip", help="Enable a remote controller at this address")
    parser.add_argument("--controller-port", type=int, default=6653)
    parser.add_argument("--bandwidth", type=float, default=10.0, help="Core link bandwidth in Mbit/s")
    parser.add_argument("--path", choices=PATHS, help="Static path or expected controller path (default: a)")
    parser.add_argument("--smoke", action="store_true", help="Check ping and egress, then exit")
    parser.add_argument("--traffic-plan", type=Path, help="Run an entry from a scenario plan")
    parser.add_argument("--run-id", type=int, default=1)
    parser.add_argument("--output", type=Path, help="Write traffic results to a new JSON file")
    parser.add_argument("--telemetry-interval", type=float,
                        help="Sample link counters every N seconds during a traffic run")
    args = parser.parse_args()
    if args.telemetry_interval is not None:
        if not args.traffic_plan or not 0.1 <= args.telemetry_interval <= 10:
            parser.error("--telemetry-interval requires a traffic plan and a value from 0.1 to 10")
    if bool(args.traffic_plan) != bool(args.output) or (args.traffic_plan and args.smoke):
        parser.error("provide --traffic-plan and --output together, without --smoke")
    if not math.isfinite(args.bandwidth) or args.bandwidth <= 0:
        parser.error("--bandwidth must be finite and positive")
    path = args.path or "a"
    if args.traffic_plan:
        try:
            run = select_run(json.loads(args.traffic_plan.read_text(encoding="utf-8")), args.run_id)
            phases = build_phases(run.get("scenario"), run.get("traffic_seed"),
                                  run.get("duration_seconds"), args.bandwidth)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        if args.output.exists():
            parser.error("--output must name a new file")
        if not shutil.which("iperf3"):
            parser.error("traffic runs require iperf3")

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
            net.addSwitch(name, dpid=f"{int(name[1:]):016x}",
                          protocols="OpenFlow13", failMode="secure")
        for left, right in CORE_LINKS + ACCESS_LINKS:
            shaping = {"bw": args.bandwidth} if (left, right) in CORE_LINKS else {}
            net.addLink(net.get(left), net.get(right),
                        port1=SWITCH_PORTS.get((left, right)),
                        port2=SWITCH_PORTS.get((right, left)), **shaping)
        net.start()

        if not args.controller_ip:
            install_path(net, PATHS[path])
            print(f"Path {path.upper()}: {' -> '.join(PATHS[path])}")
        if args.smoke:
            if args.controller_ip:
                wait_for_controller_forwarding(net)
            smoke_test(net, path)
        elif args.traffic_plan:
            if args.controller_ip:
                wait_for_controller_forwarding(net)
            try:
                measurements = execute_run(net, phases, args.bandwidth, args.telemetry_interval)
                with args.output.open("x", encoding="utf-8") as output:
                    json.dump({"schema_version": 1, "run": run, "requested_path": path,
                               "mode": "controller" if args.controller_ip else "static",
                               "bandwidth_mbps": args.bandwidth, "phases": measurements},
                              output, indent=2)
                    output.write("\n")
            except (OSError, RuntimeError) as error:
                raise SystemExit(f"Traffic run failed: {error}") from error
            print(f"Saved run {args.run_id} to {args.output}")
        else:
            CLI(net)
    finally:
        net.stop()


if __name__ == "__main__":
    main()
