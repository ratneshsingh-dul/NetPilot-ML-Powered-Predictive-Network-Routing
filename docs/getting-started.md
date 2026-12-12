# Getting started

The planner and unit tests run on Windows or Linux with Python 3. The live network uses Mininet and Open vSwitch on Linux. An Ubuntu VM is suitable.

```sh
python -m unittest discover -s tests -v
python tools/scenario_plan.py --seed 42 --count 12
```

The planner outputs a reusable schedule. The traffic runner executes a selected entry in the local lab.

## Verify both paths on Ubuntu

```sh
sudo apt-get update
sudo apt-get install -y mininet openvswitch-switch iputils-ping
sudo systemctl start openvswitch-switch
sudo python3 network/topology.py --path a --smoke
sudo python3 network/topology.py --path b --smoke
```

Each run sends three ICMP echo requests from h1 to h2 and checks that all three requests take the selected core branch and none take the alternate branch. A failed check exits with a nonzero status. For an interactive Mininet CLI, omit `--smoke` and use `h1 ping -c 3 h2` to check connectivity.

Path A goes through s2 and path B through s3. By default each core link has a 10 Mbit/s cap. The shared access links are unshaped so they do not cap the two paths at the same configured rate. Static mode installs explicit OpenFlow 1.3 rules for IPv4 and ARP with [ovs-ofctl](https://www.openvswitch.org/support/dist-docs/ovs-ofctl.8.html).

## Run the NetPilot controller

Start the controller in one terminal from the repository root. The lab uses [OS-Ken 3.1.1](https://docs.openstack.org/os-ken/2025.2/components.html) for its OpenFlow 1.3 connection and message handling.

```sh
sudo apt-get install -y python3-venv
python3 -m venv .venv
.venv/bin/pip install os-ken==3.1.1
PYTHONPATH="$PWD" NETPILOT_PATH=b .venv/bin/osken-manager \
  --ofp-listen-host 127.0.0.1 --ofp-tcp-listen-port 6653 network.controller
```

Run the smoke check in a second terminal:

```sh
sudo python3 network/topology.py --controller-ip 127.0.0.1 --path b --smoke
```

The controller installs explicit ARP and IPv4 rules in both directions when a switch connects. The unused middle switch receives no forwarding rules. Set `NETPILOT_PATH` to `a` or `b` before starting the controller. The topology's `--path` argument tells the smoke check which branch to expect in remote mode. The controller makes the forwarding decision. Use a fresh lab instance when changing paths.

## Run a repeatable traffic scenario

```sh
sudo apt-get install -y iperf3
mkdir -p results
python3 tools/scenario_plan.py --seed 42 --count 4 > results/plan.json
sudo python3 network/topology.py --path a --traffic-plan results/plan.json \
  --run-id 3 --output results/mixed-path-a.json
```

Runs 1 through 4 are gradual load, bursts, mixed UDP and short TCP flows, and a shifting bottleneck. The shifting scenario alternates a reduced forward-link capacity between the two branches. It changes the network conditions while the selected static route stays fixed.

Use the same plan, run ID and link bandwidth when comparing routes. Pass a fresh output filename for each run. The JSON saves the offered workload and raw [iperf3 measurements](https://software.es.net/iperf/invoking.html) for each phase. These are workload measurements for a single run. Comparing routing policies requires repeated runs under the same conditions.

## Collect link telemetry

Add `--telemetry-interval 0.5` to a traffic run to collect nominal half-second samples. Each phase gains a `link_samples` array with rows for paths A and B. The collector reads Linux transmit counters from the two switch interfaces where traffic branches from s1. [Linux network interface counters](https://docs.kernel.org/networking/statistics.html)

Each row includes a Unix timestamp, elapsed time within the phase, the actual sampling interval, and the configured capacity of that branch. It also includes the transmit bitrate, packet and interface-drop deltas, and utilization as a fraction of configured capacity. Utilization may briefly exceed 1 because of bursts and short measurement windows. The final interval in a phase may be shorter than requested. A reset counter yields null measurements for that interval.

The interface drop counter covers only drops reported by that interface. Use iperf3 receiver statistics for end-to-end datagram loss. Keep complete runs together when preparing training and test sets. The Linux workflow publishes the sample runs as the `traffic-telemetry` artifact when the integration job succeeds.
