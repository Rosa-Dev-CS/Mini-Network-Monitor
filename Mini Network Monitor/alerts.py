import os
import time
import logging
import ipaddress
from datetime import datetime
import database

# Try to import winsound for Windows notification sounds
try:
    import winsound
except ImportError:
    winsound = None

logger = logging.getLogger("NetworkMonitor")

class AlertManager:
    def __init__(self, ui_callback=None):
        self.ui_callback = ui_callback
        
        # Load thresholds from database
        self.refresh_thresholds()
        
        # Cooldown management to prevent spamming alerts (in seconds)
        self.cooldown_period = 30
        self.last_alert_times = {
            "download_exceeded": 0.0,
            "upload_exceeded": 0.0,
            "connections_exceeded": 0.0,
            "disconnection": 0.0,
            "unknown_ip": 0.0
        }
        
        # Keep track of previous connection state
        self.was_connected = True
        
        # Logged unknown IPs during session to prevent repeated alerts
        self.notified_unknown_ips = set()

    def refresh_thresholds(self):
        """Reloads settings and thresholds from the database."""
        try:
            self.download_threshold_mb = float(database.get_setting("download_threshold", "10.0"))
            self.upload_threshold_mb = float(database.get_setting("upload_threshold", "5.0"))
            self.max_connections_threshold = int(database.get_setting("max_connections", "150"))
            self.sound_enabled = database.get_setting("sound_alerts", "1") == "1"
            
            # Parse known IPs
            ips_str = database.get_setting("known_ips", "")
            self.known_ips = set(ip.strip() for ip in ips_str.split(",") if ip.strip())
        except Exception as e:
            logger.error(f"Error loading alert thresholds: {e}")
            self.download_threshold_mb = 10.0
            self.upload_threshold_mb = 5.0
            self.max_connections_threshold = 150
            self.sound_enabled = True
            self.known_ips = set()

    def play_alert_sound(self):
        """Plays a system alert sound asynchronously."""
        if not self.sound_enabled:
            return
        try:
            if winsound:
                # MB_ICONEXCLAMATION is a modern notification chime
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            else:
                # Fallback terminal bell
                print("\a", end="", flush=True)
        except Exception as e:
            logger.debug(f"Could not play alert sound: {e}")

    def trigger_alert(self, alert_key: str, alert_type: str, message: str, severity: str = "Warning"):
        """Logs, plays sound, and notifies the UI about a triggered alert."""
        current_time = time.time()
        
        # Check cooldown to prevent duplicate logs/popups
        last_triggered = self.last_alert_times.get(alert_key, 0.0)
        if current_time - last_triggered < self.cooldown_period:
            return
            
        self.last_alert_times[alert_key] = current_time
        
        # Save to database
        database.log_alert(alert_type, message, severity)
        
        # Log to file
        log_msg = f"[{severity}] {alert_type}: {message}"
        logger.warning(log_msg)
        
        # Play beep sound
        self.play_alert_sound()
        
        # Invoke UI callback if provided
        if self.ui_callback:
            try:
                self.ui_callback(alert_type, message, severity)
            except Exception as e:
                logger.error(f"UI Alert callback failed: {e}")

    def is_private_ip(self, ip_str: str) -> bool:
        """Determines if an IP address is a private, loopback, or local link address."""
        if not ip_str or ip_str == "*" or ip_str == "0.0.0.0" or ip_str == "::":
            return True
        try:
            ip = ipaddress.ip_address(ip_str)
            return ip.is_private or ip.is_loopback or ip.is_multicast or ip.is_link_local
        except ValueError:
            return True # If it cannot parse, ignore or treat as local safety-wise

    def check_metrics(self, download_kbps: float, upload_kbps: float, active_connections: int, is_connected: bool, connections_list: list):
        """Checks current network metrics against active thresholds to fire alerts."""
        # 1. Check internet disconnection state
        if not is_connected and self.was_connected:
            self.trigger_alert(
                "disconnection", 
                "Internet Disconnected", 
                "The internet connection has been lost.", 
                "Critical"
            )
            self.was_connected = False
        elif is_connected and not self.was_connected:
            self.trigger_alert(
                "disconnection", 
                "Internet Restored", 
                "The internet connection has been restored.", 
                "Warning"
            )
            self.was_connected = True

        # If not connected, skip threshold checks since speeds will be near zero anyway
        if not is_connected:
            return

        # 2. Check download speed threshold
        download_mbps = download_kbps / 1024.0
        if download_mbps > self.download_threshold_mb:
            self.trigger_alert(
                "download_exceeded",
                "High Download Speed",
                f"Download speed of {download_mbps:.1f} MB/s exceeded threshold ({self.download_threshold_mb} MB/s)",
                "Warning"
            )

        # 3. Check upload speed threshold
        upload_mbps = upload_kbps / 1024.0
        if upload_mbps > self.upload_threshold_mb:
            self.trigger_alert(
                "upload_exceeded",
                "High Upload Speed",
                f"Upload speed of {upload_mbps:.1f} MB/s exceeded threshold ({self.upload_threshold_mb} MB/s)",
                "Warning"
            )

        # 4. Check active connections count
        if active_connections > self.max_connections_threshold:
            self.trigger_alert(
                "connections_exceeded",
                "High Connection Count",
                f"Active connections ({active_connections}) exceeded threshold ({self.max_connections_threshold})",
                "Warning"
            )

        # 5. Check unknown public IPs
        for conn in connections_list:
            r_ip = conn.get("remote_ip")
            if r_ip and not self.is_private_ip(r_ip):
                if r_ip not in self.known_ips and r_ip not in self.notified_unknown_ips:
                    self.notified_unknown_ips.add(r_ip)
                    # Trigger alert for this unknown IP
                    self.trigger_alert(
                        "unknown_ip",
                        "Unknown IP Connected",
                        f"Active connection established to unknown external IP: {r_ip}",
                        "Warning"
                    )
                    break # Only alert on one per cycle to avoid flooding
