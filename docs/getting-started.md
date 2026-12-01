# Getting started

The network testbed requires Linux with Mininet, Open vSwitch, and a loop-aware OpenFlow 1.3 controller. A Linux virtual machine is suitable. The Python planning tool and its tests run on Windows or Linux with Python 3.

## Check the experiment planner

From the repository root:

```sh
python -m unittest discover -s tests -v
python tools/scenario_plan.py --seed 42 --count 12
```

The output is a plan, not generated traffic or benchmark results. Reuse the same plan when comparing routing policies. Scenario execution and measurements are planned work.

## Start the testbed

After installing Mininet and Open vSwitch in Linux and starting a compatible controller on port 6653:

```sh
sudo python3 network/topology.py --controller-ip 127.0.0.1 --controller-port 6653
```

The topology contains a loop. A controller that floods packets without spanning-tree or explicit loop-free rules can create a broadcast storm; use loop-aware forwarding. A controller is not included yet, so connectivity is not expected until one is configured. Exit the Mininet CLI with `exit`; Mininet will stop the network. Installation and end-to-end connectivity remain to be verified in a Linux environment.
