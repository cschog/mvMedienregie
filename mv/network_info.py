"""Read-only network diagnostics for tablet control of Companion."""
import ipaddress
import json
import socket
import subprocess


def _run(*args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=4, check=False)
        return p.stdout.strip() if p.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _json(*args):
    try:
        return json.loads(_run(*args) or "[]")
    except (ValueError, TypeError):
        return []


def _tcp(host, port):
    try:
        with socket.create_connection((host, port), timeout=0.7):
            return True
    except (OSError, ValueError):
        return False


def inspect(port):
    """Return one entry for each active physical IPv4 interface. No settings changed."""
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("Ungültiger Companion-Port")
    addresses = _json("ip", "-j", "-4", "address", "show", "up")
    routes = _json("ip", "-j", "-4", "route", "show", "default")
    gateways = {}
    if isinstance(routes, list):
        for route in routes:
            if route.get("dev") and route.get("gateway"):
                gateways[route["dev"]] = route["gateway"]
    connections = []
    for item in addresses if isinstance(addresses, list) else []:
        device = item.get("ifname", "")
        if device == "lo" or device.startswith(("docker", "veth", "virbr", "br-", "tailscale", "tun", "wg")):
            continue
        ips = []
        for info in item.get("addr_info", []):
            value = info.get("local", "")
            try:
                ip = ipaddress.ip_address(value)
                if ip.version == 4 and not ip.is_loopback and not ip.is_link_local:
                    ips.append(value)
            except ValueError:
                continue
        if not ips:
            continue
        kind = _run("nmcli", "-g", "GENERAL.TYPE", "device", "show", device).lower()
        wifi = "wifi" in kind or device.startswith(("wl", "wlan"))
        name = _run("nmcli", "-g", "GENERAL.CONNECTION", "device", "show", device)
        ssid = ""
        if wifi:
            ssid = _run("nmcli", "-g", "802-11-wireless.ssid", "connection", "show", name) if name else ""
            if not ssid:
                listing = _run("nmcli", "-t", "-f", "IN-USE,SSID", "device", "wifi", "list", "ifname", device)
                ssid = next((line[2:].replace("\\:", ":") for line in listing.splitlines() if line.startswith("*:")), "")
        for ip in ips:
            connections.append({
                "device": device, "type": "WLAN" if wifi else "LAN / Netzwerk",
                "name": name or "Nicht bekannt", "ssid": ssid,
                "ip": ip, "gateway": gateways.get(device, ""),
                "url": "http://%s:%d/tablet" % (ip, port),
                "reachable": _tcp(ip, port),
            })
    connections.sort(key=lambda c: (c["type"] != "WLAN", c["device"]))
    local = _tcp("127.0.0.1", port)
    return {"connections": connections, "local": local, "port": port,
            "remote": any(c["reachable"] for c in connections)}
