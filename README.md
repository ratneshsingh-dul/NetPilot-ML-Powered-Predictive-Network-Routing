# NetPilot

**ML-powered predictive network routing**

NetPilot is a software-defined networking project aimed at predicting link congestion and choosing a healthy path for new flows. The project will run in a controlled Mininet testbed and include a live demonstration and repeatable performance comparisons.

## What we are building

- A virtual network with at least two paths between client and server.
- A controller that collects network telemetry and applies forwarding rules.
- A machine-learning model that predicts near-future congestion from past and current measurements.
- Static, reactive threshold-based, and predictive routing policies.
- A dashboard and repeatable experiments comparing the policies.

The two-path lab and traffic-plan generator are available. The external controller, predictor, and dashboard are planned.

## How we will evaluate it

Run each policy against the same traffic scenarios, including gradual load increases, sudden bursts, mixed short and long flows, and changing bottlenecks. Use repeated runs, hold out complete runs for evaluation, and report per-scenario results and variability.

Measure application throughput, latency (including tail latency), packet loss, time spent congested, and unnecessary routing changes. Compare predictive routing against both static routing and a reasonable reactive threshold policy. Report cases where a baseline wins as well as cases where NetPilot helps. No performance improvement is claimed until measured.

## 15-day target

1. Set up the environment and repository.
2. Build the two-path topology.
3. Connect the SDN controller and implement forwarding.
4. Create repeatable traffic scenarios.
5. Collect telemetry.
6. Prepare congestion labels and data splits.
7. Train an initial predictor.
8. Connect live telemetry to predictions.
9. Implement static and reactive baselines.
10. Implement predictive routing for new flows.
11. Add health checks and safe fallback behavior.
12. Build the dashboard.
13. Run controlled comparisons.
14. Document setup and results.
15. Prepare the demo and interview walkthrough.

## Status

Day 2 adds explicit static forwarding along either core path and a Linux smoke test for connectivity and egress. See [Getting started](docs/getting-started.md) for commands. This connectivity check precedes any performance benchmarks.
