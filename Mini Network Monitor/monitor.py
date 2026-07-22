import time
import threading
import psutil
import socket
import logging
from datetime import datetime
import database
from alerts import AlertManager
from network import get_active_connections, PacketSniffer

logger = logging.getLogger("NetworkMonitor")

def check_internet_connection() -> bool:
    """Verifies internet connectivity by attempting to resolve a major domain."""
    try:
        socket.setdefaulttimeout(1.5)
        # Attempt to resolve Google DNS IP or host name
        socket.gethostbyname("dns.google")
        return True
    except socket.error:
        return False

class NetworkMonitor:
    """Core monitoring daemon running in a background thread."""
    def __init__(self, ui_alert_callback=None):
        self.is_running = False
        self.monitor_thread = None
        self.alert_manager = AlertManager(ui_callback=ui_alert_callback)
        self.packet_sniffer = PacketSniffer()
        
        # Latest calculated metrics
        self.upload_speed = 0.0      # KB/s
        self.download_speed = 0.0    # KB/s
        self.total_sent = 0          # Bytes
        self.total_recv = 0          # Bytes
        self.total_packets_sent = 0
        self.total_packets_recv = 0
        self.active_connections_count = 0
        self.is_connected = False
        
        # History lists for Matplotlib charting (last 60 seconds)
        self.chart_history_size = 60
        self.upload_history = [0.0] * self.chart_history_size
        self.download_history = [0.0] * self.chart_history_size
        
        # Diagnostics
        self.ping_latency = -1.0 # ms
        self.public_ip = "Fetching..."
        
        # Database commit interval control
        self.db_save_counter = 0
        self.db_save_interval = 5 # Save to DB every 5 seconds
        
        # Thread locks
        self.lock = threading.Lock()

    def start(self):
        """Starts the background monitor thread."""
        if self.is_running:
            return
            
        self.is_running = True
        
        # Start Scapy Sniffer (it will fail gracefully if missing)
        self.packet_sniffer.start()
        
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        
        # Start a quick separate thread to fetch public IP so it doesn't block main loop
        threading.Thread(target=self._fetch_public_ip_async, daemon=True).start()
        
        logger.info("Network Monitor daemon started.")

    def stop(self):
        """Stops the monitoring thread and sniffer."""
        self.is_running = False
        self.packet_sniffer.stop()
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1.0)
        logger.info("Network Monitor daemon stopped.")

    def _fetch_public_ip_async(self):
        """Asynchronously fetches public IP address to avoid blocking."""
        from utils import get_public_ip
        ip = get_public_ip()
        with self.lock:
            self.public_ip = ip

    def _monitor_loop(self):
        """Continuous thread loop monitoring speed, packets, and alerts."""
        # Get baseline values
        try:
            net_io = psutil.net_io_counters()
            prev_sent = net_io.bytes_sent
            prev_recv = net_io.bytes_recv
            prev_time = time.time()
        except Exception as e:
            logger.error(f"Error initializing net I/O counters: {e}")
            prev_sent = 0
            prev_recv = 0
            prev_time = time.time()

        # Interval speed check
        while self.is_running:
            try:
                # Sleep dynamic amount depending on user preference
                refresh_str = database.get_setting("refresh_interval", "1.0")
                try:
                    refresh_interval = float(refresh_str)
                except ValueError:
                    refresh_interval = 1.0
                
                time.sleep(refresh_interval)
                
                # Check connection status
                is_conn = check_internet_connection()
                
                # Fetch new counters
                net_io = psutil.net_io_counters()
                curr_sent = net_io.bytes_sent
                curr_recv = net_io.bytes_recv
                curr_time = time.time()
                
                # Deltas
                delta_sent = curr_sent - prev_sent
                delta_recv = curr_recv - prev_recv
                delta_time = curr_time - prev_time
                
                if delta_time <= 0:
                    delta_time = 1.0
                    
                # Calculate speed (KB/s)
                up_speed = (delta_sent / 1024.0) / delta_time
                down_speed = (delta_recv / 1024.0) / delta_time
                
                # Fetch active connections
                conns = get_active_connections()
                conns_count = len(conns)
                
                # Thread safe update
                with self.lock:
                    self.upload_speed = up_speed
                    self.download_speed = down_speed
                    self.total_sent = curr_sent
                    self.total_recv = curr_recv
                    self.total_packets_sent = net_io.packets_sent
                    self.total_packets_recv = net_io.packets_recv
                    self.active_connections_count = conns_count
                    self.is_connected = is_conn
                    
                    # Update charts history queues
                    self.upload_history.append(up_speed)
                    self.download_history.append(down_speed)
                    if len(self.upload_history) > self.chart_history_size:
                        self.upload_history.pop(0)
                    if len(self.download_history) > self.chart_history_size:
                        self.download_history.pop(0)
                
                # Check alert thresholds
                self.alert_manager.check_metrics(
                    download_kbps=down_speed, 
                    upload_kbps=up_speed, 
                    active_connections=conns_count, 
                    is_connected=is_conn,
                    connections_list=conns
                )
                
                # Database snapshot logging
                self.db_save_counter += 1
                if self.db_save_counter >= self.db_save_interval:
                    self.db_save_counter = 0
                    status_str = "Connected" if is_conn else "Disconnected"
                    database.save_history(
                        upload_speed=up_speed, 
                        download_speed=down_speed, 
                        active_connections=conns_count, 
                        status=status_str
                    )
                
                # Set previous values for next iteration
                prev_sent = curr_sent
                prev_recv = curr_recv
                prev_time = curr_time
                
            except Exception as e:
                logger.error(f"Error in background monitor thread: {e}")
                time.sleep(1.0) # sleep on error to avoid hot loops

    def get_current_metrics(self) -> dict:
        """Returns the latest statistics in a thread-safe dict."""
        with self.lock:
            return {
                "upload_speed": self.upload_speed,
                "download_speed": self.download_speed,
                "total_sent": self.total_sent,
                "total_recv": self.total_recv,
                "packets_sent": self.total_packets_sent,
                "packets_recv": self.total_packets_recv,
                "connections": self.active_connections_count,
                "is_connected": self.is_connected,
                "public_ip": self.public_ip,
                "ping_latency": self.ping_latency
            }

    def update_ping_latency(self):
        """Runs the ping latency update (called periodically by UI thread or separate scheduler)."""
        from utils import check_ping_latency
        latency = check_ping_latency()
        with self.lock:
            self.ping_latency = latency
