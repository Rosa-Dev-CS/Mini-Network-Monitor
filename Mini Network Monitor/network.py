import socket
import psutil
import logging
import threading
import time

logger = logging.getLogger("NetworkMonitor")

# Try to import scapy for optional advanced packet capture
try:
    import scapy.all as scapy
    SCAPY_AVAILABLE = True
except Exception as e:
    logger.warning(f"Scapy not available or error importing: {e}")
    SCAPY_AVAILABLE = False

def get_process_name(pid: int) -> str:
    """Helper to safely fetch process name by PID."""
    if pid is None or pid < 0:
        return "System"
    try:
        proc = psutil.Process(pid)
        return proc.name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return "Unknown"

def get_interfaces_info() -> list:
    """Gathers all network adapters with IP addresses, MAC addresses, status, etc."""
    interfaces = []
    try:
        if_addrs = psutil.net_if_addrs()
        if_stats = psutil.net_if_stats()
        
        for name, addrs in if_addrs.items():
            stats = if_stats.get(name)
            is_up = stats.isup if stats else False
            speed = stats.speed if stats else 0 # Speed in Mb/s
            
            ipv4_addr = "N/A"
            netmask = "N/A"
            broadcast = "N/A"
            mac_addr = "N/A"
            
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    ipv4_addr = addr.address
                    netmask = addr.netmask
                    broadcast = addr.broadcast or "N/A"
                elif 'link' in str(addr.family).lower() or addr.family == getattr(socket, 'AF_LINK', -1):
                    mac_addr = addr.address
            
            interfaces.append({
                "name": name,
                "status": "Connected" if is_up else "Disconnected",
                "ipv4": ipv4_addr,
                "netmask": netmask,
                "broadcast": broadcast,
                "mac": mac_addr,
                "speed": f"{speed} Mbps" if speed > 0 else "N/A"
            })
    except Exception as e:
        logger.error(f"Error fetching interfaces: {e}")
    return interfaces

def get_active_connections() -> list:
    """Retrieves all active network connections, mapping to local ports and process names."""
    connections = []
    try:
        conns = psutil.net_connections(kind='inet')
        for conn in conns:
            # Build addresses
            local_addr = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "N/A"
            remote_addr = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "N/A"
            
            # Fetch process details
            pname = get_process_name(conn.pid)
            
            # Protocol formatting
            proto = "TCP" if conn.type == socket.SOCK_STREAM else "UDP"
            
            connections.append({
                "pid": conn.pid or "N/A",
                "process": pname,
                "local_addr": local_addr,
                "remote_addr": remote_addr,
                "remote_ip": conn.raddr.ip if conn.raddr else "",
                "remote_port": conn.raddr.port if conn.raddr else "",
                "local_port": conn.laddr.port if conn.laddr else "",
                "protocol": proto,
                "status": conn.status
            })
    except Exception as e:
        logger.error(f"Error fetching active connections: {e}")
    return connections

class PacketSniffer:
    """Sniffs and counts network packets, attributing bytes to specific processes in real-time."""
    def __init__(self):
        self.total_packets = 0
        self.tcp_count = 0
        self.udp_count = 0
        self.icmp_count = 0
        self.dns_count = 0
        self.other_count = 0
        
        # Mapping processes to bandwidth usage (bytes)
        # { process_name: { "sent": bytes, "recv": bytes } }
        self.process_traffic = {}
        self.traffic_lock = threading.Lock()
        
        # Connection status tracking
        self.is_running = False
        self.sniffer_thread = None
        self.error_msg = ""
        
        # Suspicious port logs
        # List of dict: {timestamp, pid, pname, port, desc}
        self.suspicious_events = []
        
        # Well known malicious or unsafe ports (V2 feature)
        self.suspicious_ports = {
            21: "FTP (Unencrypted credentials)",
            23: "Telnet (Unencrypted connection)",
            445: "SMB (Target for EternalBlue exploit)",
            3389: "RDP (Exposed Remote Desktop)",
            4444: "Metasploit Default Listener",
            6667: "IRC Botnet Standard Port",
            135: "RPC Endpoint Mapper",
            137: "NetBIOS Name Service",
            139: "NetBIOS Session Service"
        }

    def start(self):
        """Starts the background sniffer thread if Scapy is available."""
        if not SCAPY_AVAILABLE:
            self.error_msg = "Scapy package is not installed."
            return False
            
        self.is_running = True
        self.error_msg = ""
        self.sniffer_thread = threading.Thread(target=self._sniff_loop, daemon=True)
        self.sniffer_thread.start()
        logger.info("Scapy Packet Sniffer thread started.")
        return True

    def stop(self):
        """Stops the background sniffer thread."""
        self.is_running = False
        logger.info("Scapy Packet Sniffer thread stopped.")

    def _sniff_loop(self):
        """Main Scapy sniff loop inside the background thread."""
        try:
            # We check if self.is_running inside the stop filter of scapy sniff
            scapy.sniff(
                prn=self._packet_callback,
                store=0,
                stop_filter=lambda p: not self.is_running,
                timeout=1
            )
        except Exception as e:
            self.error_msg = str(e)
            self.is_running = False
            logger.error(f"Error in Scapy sniff thread: {e}")

    def _packet_callback(self, pkt):
        """Callback to analyze each sniffed packet."""
        try:
            self.total_packets += 1
            
            # Protocols analysis
            if pkt.haslayer(scapy.TCP):
                self.tcp_count += 1
                proto = "TCP"
                sport = pkt[scapy.TCP].sport
                dport = pkt[scapy.TCP].dport
            elif pkt.haslayer(scapy.UDP):
                self.udp_count += 1
                proto = "UDP"
                sport = pkt[scapy.UDP].sport
                dport = pkt[scapy.UDP].dport
                # Check for DNS (Standard UDP Port 53)
                if sport == 53 or dport == 53:
                    self.dns_count += 1
            elif pkt.haslayer(scapy.ICMP):
                self.icmp_count += 1
                proto = "ICMP"
                sport, dport = None, None
            else:
                self.other_count += 1
                proto = None
                sport, dport = None, None

            # Process Traffic Attribution (V2 implementation)
            if proto in ("TCP", "UDP") and sport and dport:
                pkt_len = len(pkt)
                self._attribute_traffic_to_process(sport, dport, proto, pkt_len)

            # Suspicious Port Detection (V2 implementation)
            if dport in self.suspicious_ports:
                self._log_suspicious_port(dport, "Outgoing")
            elif sport in self.suspicious_ports:
                self._log_suspicious_port(sport, "Incoming")

        except Exception as e:
            # Silence internal packet errors to prevent crashing
            pass

    def _attribute_traffic_to_process(self, sport: int, dport: int, proto: str, pkt_len: int):
        """Helper to match ports against psutil connection table and track traffic bytes."""
        try:
            # To optimize, we query psutil net_connections occasionally,
            # but to be simple and accurate, we match sport/dport
            # We map: is our host the source (sport) or the destination (dport)?
            # Let's check connections to see which port matches our active ports.
            # (In a real system, we look for a local port match in our active connections)
            # Since psutil might be heavy, we query the local socket mapping
            conns = psutil.net_connections(kind='inet')
            local_ports = {c.laddr.port: (c.pid, get_process_name(c.pid)) for c in conns if c.laddr}
            
            pname = None
            is_sent = True
            
            if sport in local_ports:
                pid, pname = local_ports[sport]
                is_sent = True
            elif dport in local_ports:
                pid, pname = local_ports[dport]
                is_sent = False
                
            if pname:
                with self.traffic_lock:
                    if pname not in self.process_traffic:
                        self.process_traffic[pname] = {"sent": 0, "recv": 0}
                    if is_sent:
                        self.process_traffic[pname]["sent"] += pkt_len
                    else:
                        self.process_traffic[pname]["recv"] += pkt_len
        except Exception:
            pass

    def _log_suspicious_port(self, port: int, direction: str):
        """Logs an event when connection is made on a suspicious port."""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        desc = self.suspicious_ports.get(port, "Malicious activity potential")
        
        # Check if already logged recently
        for event in self.suspicious_events[-10:]:
            if event["port"] == port and event["direction"] == direction:
                return # Avoid duplicate logging
                
        # Find process
        pname = "System"
        try:
            conns = psutil.net_connections(kind='inet')
            for c in conns:
                if c.laddr and c.laddr.port == port:
                    pname = get_process_name(c.pid)
                    break
        except Exception:
            pass
            
        event = {
            "timestamp": timestamp,
            "port": port,
            "direction": direction,
            "process": pname,
            "description": desc
        }
        self.traffic_lock.acquire()
        self.suspicious_events.append(event)
        if len(self.suspicious_events) > 100:
            self.suspicious_events.pop(0)
        self.traffic_lock.release()
        logger.warning(f"Suspicious port connection detected: Port {port} ({direction}) by process '{pname}'")

    def get_process_bandwidth_data(self) -> list:
        """Returns sorted list of processes with their accumulated network traffic bytes."""
        with self.traffic_lock:
            data = []
            for pname, traffic in self.process_traffic.items():
                data.append({
                    "process": pname,
                    "sent": traffic["sent"],
                    "recv": traffic["recv"],
                    "total": traffic["sent"] + traffic["recv"]
                })
            # Sort by total traffic descending
            data.sort(key=lambda x: x["total"], reverse=True)
            return data
            
    def get_suspicious_events(self) -> list:
        """Returns log of suspicious port activities."""
        with self.traffic_lock:
            return list(self.suspicious_events)

    def get_stats(self) -> dict:
        """Returns summary of sniffed protocol counts."""
        return {
            "total": self.total_packets,
            "tcp": self.tcp_count,
            "udp": self.udp_count,
            "icmp": self.icmp_count,
            "dns": self.dns_count,
            "other": self.other_count
        }
