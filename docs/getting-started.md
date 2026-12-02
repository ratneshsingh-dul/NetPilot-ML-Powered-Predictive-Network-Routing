# Getting started

The planner and unit tests run on Windows or Linux with Python 3. The live network uses Mininet and Open vSwitch on Linux. An Ubuntu VM is suitable.

```sh
python -m unittest discover -s tests -v
python tools/scenario_plan.py --seed 42 --count 12
```

The planner outputs a reusable schedule for comparisons. It does not execute traffic.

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
