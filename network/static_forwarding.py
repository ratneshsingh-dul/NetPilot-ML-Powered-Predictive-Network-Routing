"""Install loop-free IPv4 and ARP forwarding on one path in the lab."""
import subprocess


def rules_for_ports(left, right):
    """Return symmetric rules for two OpenFlow ports, with implicit drop."""
    return [
        f"priority=100,{protocol},in_port={source},actions=output:{destination}"
        for source, destination in ((left, right), (right, left))
        for protocol in ("arp", "ip")
    ]


def install_path(net, path):
    for previous, name, following in zip(path, path[1:], path[2:]):
        switch = net.get(name)
        ports = [
            switch.ports[switch.connectionsTo(net.get(neighbor))[0][0]]
            for neighbor in (previous, following)
        ]
        subprocess.run(
            ["ovs-ofctl", "-O", "OpenFlow13", "add-flows", name, "-"],
            input="\n".join(rules_for_ports(*ports)) + "\n",
            text=True,
            check=True,
            timeout=10,
        )
