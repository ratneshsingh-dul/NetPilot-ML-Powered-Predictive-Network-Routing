"""Execute a traffic run between the two hosts in the local Mininet lab."""
import json
import subprocess
import tempfile
import time
from contextlib import ExitStack

if __package__:
    from .telemetry import PhaseSampler
else:
    from telemetry import PhaseSampler


UDP_PORT = 5201
TCP_PORT = 5202


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def start_server(stack, host, port):
    server = host.popen(["iperf3", "-s", "-p", str(port)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stack.callback(stop_process, server)
    deadline = time.monotonic() + 5
    while server.poll() is None and time.monotonic() < deadline:
        out, _, status = host.pexec(["ss", "-H", "-ltn", "sport", "=", f":{port}"])
        if status == 0 and out.strip():
            return
        time.sleep(0.1)
    raise RuntimeError(f"iperf3 server on port {port} did not start")


def execute_phase(host, destination, phase, sampler=None):
    seconds = phase["duration_seconds"]
    base = ["iperf3", "-c", destination, "-J", "--connect-timeout", "3000"]
    clients = [("udp", base + [
        "-p", str(UDP_PORT), "-t", str(seconds), "-u", "-b", str(phase["udp_bits_per_second"]),
    ])]
    if phase["tcp_seconds"]:
        clients.append(("tcp", base + [
            "-p", str(TCP_PORT), "-t", str(phase["tcp_seconds"]),
        ]))

    with ExitStack() as stack:
        processes = []
        for protocol, command in clients:
            output = stack.enter_context(tempfile.TemporaryFile())
            process = host.popen(command, stdout=output, stderr=subprocess.STDOUT)
            stack.callback(stop_process, process)
            processes.append((protocol, process, output))

        measurements = {}
        deadline = time.monotonic() + seconds + 10
        for protocol, process, output in processes:
            try:
                if sampler is None:
                    status = process.wait(timeout=max(0, deadline - time.monotonic()))
                else:
                    status = sampler.wait(process, deadline)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError(f"{protocol} client timed out") from error
            output.seek(0)
            raw = output.read()
            try:
                result = json.loads(raw)
            except ValueError as error:
                raise RuntimeError(f"{protocol} client returned invalid JSON: {raw[-300:]!r}") from error
            if status or result.get("error"):
                raise RuntimeError(f"{protocol} client failed: {result.get('error') or status}")
            measurements[protocol] = result
        return measurements


def execute_run(net, phases, bandwidth, telemetry_interval=None):
    h1, h2 = net.get("h1", "h2")
    edge = net.get("s1")
    links = {}
    if telemetry_interval is not None or any(phase["bottleneck_path"] for phase in phases):
        for path, next_switch in (("a", "s2"), ("b", "s3")):
            links[path], _ = edge.connectionsTo(net.get(next_switch))[0]
    measurements = []
    with ExitStack() as stack:
        start_server(stack, h2, UDP_PORT)
        if any(phase["tcp_seconds"] for phase in phases):
            start_server(stack, h2, TCP_PORT)
        for index, phase in enumerate(phases, 1):
            capacity = {
                path: bandwidth * (0.55 if path == phase["bottleneck_path"] else 1)
                for path in ("a", "b")
            }
            if phase["bottleneck_path"]:
                for path, interface in links.items():
                    config = interface.config(bw=capacity[path])
                    errors = [out.strip() for out in config["tcoutputs"] if out.strip()]
                    if errors:
                        raise RuntimeError(f"Could not shape {interface.name}: {'; '.join(errors)}")
            started_at = time.time()
            sampler = None
            if telemetry_interval is not None:
                sampler = PhaseSampler({path: interface.name for path, interface in links.items()},
                                       capacity, telemetry_interval)
            results = execute_phase(h1, h2.IP(), phase, sampler)
            record = {"phase": index, "started_at_unix": started_at,
                      "profile": phase, "iperf3": results}
            if sampler is not None:
                sampler.record()
                record["link_samples"] = sampler.samples
            measurements.append(record)
    return measurements
