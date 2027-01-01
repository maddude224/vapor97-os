"""Offline fixtures for the Linux tray monitor. Run python3 -B checks/bar_network.py."""
from pathlib import Path
from socket import AF_INET, AF_INET6
from types import SimpleNamespace as Data
from unittest.mock import Mock, patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_network as network


def check():
    net = Mock(AF_LINK=100)
    nic, wifi = "enp0s3", "wlan0"
    addresses, stats, counters = {}, {}, {}
    net.net_if_addrs.return_value = addresses
    net.net_if_stats.return_value = stats
    net.net_io_counters.return_value = counters

    def add(interface, address):
        ipv6 = ":" in address
        addresses[interface] = [
            Data(family=AF_INET6 if ipv6 else AF_INET, address=address,
                 netmask="ffff:ffff:ffff:ffff::" if ipv6 else "255.255.255.0"),
            Data(family=100, address="02:00:00:00:12:34")]
        stats[interface] = Data(isup=True, speed=1000)
        counters[interface] = Data(bytes_recv=200, bytes_sent=100, packets_recv=4, packets_sent=2)

    add("lo", "127.0.0.1")
    add("docker0", "172.17.0.1")
    add("eth0", "fe80::42%eth0")
    add(nic, "10.0.2.15")
    add(wifi, "192.0.2.10")
    routes = {"route": """Iface Destination Gateway Flags RefCnt Use Metric Mask
enp0s3 00000000 0102000A 0003 0 0 100 00000000
enp0s3 00000000 0202000A 0003 0 0 50 00000000
wlan0 00000000 010200C0 0003 0 0 600 00000000
broken
""", "ipv6_route": ""}
    monitor = network.Monitor(net)
    with patch.object(Path, "read_text", lambda path, **kw: routes[path.name]), \
         patch.object(network.time, "monotonic", return_value=100) as now, \
         patch.object(network.subprocess, "check_output", return_value=b'{"__MONOTONIC_TIMESTAMP":"15000000"}') as log, \
         patch.object(network, "_primary", return_value=(wifi, "Office", "802-11-wireless", "/42")) as nm:
        state = monitor.sample()
        assert (state.interface, state.name, state.kind) == (wifi, "Office", "Wi-Fi")
        assert (state.address, state.netmask, state.gateway) == ("192.0.2.10", "255.255.255.0", "192.0.2.1")
        assert state.duration == 85 and not state.sending and not state.receiving
        assert state.speed_mbps == 1000 and state.mac == "02:00:00:00:12:34"
        counters[wifi].bytes_recv += 64
        counters[wifi].packets_recv += 1
        now.return_value += 1
        state = monitor.sample()
        assert state.duration == 86 and state.receiving and not state.sending
        assert (state.rx_bytes, state.tx_bytes, state.rx_packets, state.tx_packets) == (264, 100, 5, 2)
        assert nm.call_count == 1
        counters[wifi].bytes_sent += 10
        state = monitor.sample()
        assert state.sending and not state.receiving
        nm.return_value = (wifi, "Other", "802-11-wireless", "/43")
        now.return_value += 5
        assert monitor.sample().duration == 0
        nm.return_value = None
        now.return_value += 5
        state = monitor.sample()
        assert state.interface == nic and state.gateway == "10.0.2.2" and state.kind == "Ethernet"
        stats[nic].isup = stats[wifi].isup = False
        assert monitor.sample() == network.State()
        stats[nic].isup = True
        assert monitor.sample().duration == 0 and log.call_count == 1
        routes["route"] = ""
        now.return_value += 3
        state = monitor.sample()
        assert state.interface == nic and not state.gateway and state.duration == 3
        counters[nic].bytes_recv = 0
        state = monitor.sample()
        assert state.duration == 0 and not state.receiving
        add("wg0", "2001:db8::2")
        routes["ipv6_route"] = "0 00 0 00 fe800000000000000000000000000001 1 0 0 3 wg0"
        state = monitor.sample()
        assert state.kind == "VPN" and state.gateway == "fe80::1"
        net.net_if_stats.side_effect = OSError()
        assert monitor.sample() == network.State()
        log.side_effect = PermissionError()
        assert network._activation(nic, 150) == 150
    print("PASS primary link, route fallback, IPv6, counters, activity and connection lifetime")


if __name__ == "__main__":
    check()
