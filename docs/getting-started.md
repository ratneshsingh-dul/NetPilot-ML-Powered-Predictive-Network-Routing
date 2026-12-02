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

Each run sends three ICMP echo requests from h1 to h2 and checks that the selected core branch carries traffic while the other branch remains idle at the ingress switch. A failed check exits with a nonzero status. For an interactive Mininet CLI, omit `--smoke` and use `h1 ping -c 3 h2` to check connectivity.

Path A goes through s2 and path B through s3. By default each core link has a 10 Mbit/s cap. The shared access links are unshaped so they do not cap the two paths at the same configured rate. Static mode installs explicit OpenFlow 1.3 rules for IPv4 and ARP with [ovs-ofctl](https://www.openvswitch.org/support/dist-docs/ovs-ofctl.8.html).

## Use a remote controller

Start your loop-aware OpenFlow 1.3 controller, then run:

```sh
sudo python3 network/topology.py --controller-ip 127.0.0.1 --controller-port 6653
```

The controller supplies forwarding rules in this mode. The topology has a loop, so use explicit paths or another loop prevention mechanism.
