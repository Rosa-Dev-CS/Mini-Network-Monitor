import socket
import subprocess
import time
import re
import urllib.request
import os
import logging
from datetime import datetime

logger = logging.getLogger("NetworkMonitor")

def format_speed(bytes_per_sec: float) -> str:
    """Formats bytes per second to human readable speed format."""
    if bytes_per_sec < 1024:
        return f"{bytes_per_sec:.1f} B/s"
    elif bytes_per_sec < 1024 * 1024:
        return f"{bytes_per_sec / 1024:.1f} KB/s"
    elif bytes_per_sec < 1024 * 1024 * 1024:
        return f"{bytes_per_sec / (1024 * 1024):.1f} MB/s"
    else:
        return f"{bytes_per_sec / (1024 * 1024 * 1024):.1f} GB/s"

def format_bytes(bytes_count: float) -> str:
    """Formats a byte count into human readable storage size."""
    if bytes_count < 1024:
        return f"{bytes_count:.1f} B"
    elif bytes_count < 1024 * 1024:
        return f"{bytes_count / 1024:.1f} KB"
    elif bytes_count < 1024 * 1024 * 1024:
        return f"{bytes_count / (1024 * 1024):.1f} MB"
    else:
        return f"{bytes_count / (1024 * 1024 * 1024):.1f} GB"

def format_uptime(seconds: float) -> str:
    """Formats uptime in seconds to DD:HH:MM:SS format."""
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    
    parts = []
    if days > 0:
        parts.append(f"{int(days)}d")
    if hours > 0 or days > 0:
        parts.append(f"{int(hours)}h")
    if minutes > 0 or hours > 0 or days > 0:
        parts.append(f"{int(minutes)}m")
    parts.append(f"{int(secs)}s")
    
    return " ".join(parts)

def get_hostname() -> str:
    """Retrieves current hostname."""
    try:
        return socket.gethostname()
    except Exception as e:
        logger.error(f"Error getting hostname: {e}")
        return "Unknown"

def get_local_ip() -> str:
    """Retrieves local IPv4 address by opening a dummy connection."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn't have to be reachable
        s.connect(('8.8.8.8', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

def get_public_ip() -> str:
    """Fetches public IP address using public API with fallback."""
    urls = [
        "https://api.ipify.org",
        "https://ident.me",
        "https://icanhazip.com"
    ]
    for url in urls:
        try:
            req = urllib.request.Request(
                url, 
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req, timeout=3) as response:
                ip = response.read().decode('utf-8').strip()
                if ip:
                    return ip
        except Exception as e:
            logger.debug(f"Failed to fetch public IP from {url}: {e}")
            continue
    return "Offline / Unknown"

def check_ping_latency(host="8.8.8.8") -> float:
    """Checks ping latency to a given host using system ping command.
    Returns latency in milliseconds, or -1 if host is unreachable.
    """
    try:
        # Run ping command with 1 packet and 1000ms timeout
        # Windows uses -n and -w (timeout in ms)
        cmd = ["ping", "-n", "1", "-w", "1000", host]
        
        # Hide the console window on Windows when starting process
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            startupinfo=startupinfo
        )
        stdout, stderr = process.communicate()
        
        if process.returncode == 0:
            # Match patterns like time=12ms or time<1ms
            match = re.search(r"time[=<]([0-9]+)\s*ms", stdout, re.IGNORECASE)
            if match:
                return float(match.group(1))
            
            # Fallback check for average time summary in output
            # Average = 23ms
            avg_match = re.search(r"Average\s*=\s*([0-9]+)\s*ms", stdout, re.IGNORECASE)
            if avg_match:
                return float(avg_match.group(1))
            
            return 1.0 # default low number if succeeded but parsing failed
    except Exception as e:
        logger.error(f"Error checking ping latency: {e}")
    return -1.0

def dns_lookup(domain: str) -> list:
    """Performs DNS lookup for a domain and returns list of IP addresses."""
    try:
        domain = domain.strip()
        if not domain:
            return []
        # Strip protocol if user entered URL by mistake
        domain = re.sub(r'^https?://', '', domain)
        domain = domain.split('/')[0].split(':')[0]
        
        addr_info = socket.getaddrinfo(domain, None)
        ips = list(set([info[4][0] for info in addr_info if info[0] == socket.AF_INET]))
        return ips
    except Exception as e:
        logger.error(f"DNS lookup failed for {domain}: {e}")
        return []

def create_default_icon(filepath: str):
    """Generates a modern flat icon for the application if it doesn't exist."""
    dir_name = os.path.dirname(filepath)
    if dir_name and not os.path.exists(dir_name):
        os.makedirs(dir_name, exist_ok=True)
        
    if os.path.exists(filepath):
        return
        
    try:
        from PIL import Image, ImageDraw
        # Create a 256x256 image with transparent background
        img = Image.new('RGBA', (256, 256), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Draw a beautiful dark modern shield with network lines
        # Background dark blue-grey circle
        draw.ellipse([20, 20, 236, 236], fill=(37, 37, 56, 255))
        
        # Shield shape points
        shield_pts = [
            (128, 50),   # Top center
            (200, 70),   # Top right
            (180, 160),  # Mid right
            (128, 210),  # Bottom center
            (76, 160),   # Mid left
            (56, 70)     # Top left
        ]
        draw.polygon(shield_pts, fill=(30, 144, 255, 255), outline=(137, 180, 250, 255), width=6)
        
        # Inner shield decor (lighter blue highlight)
        inner_pts = [
            (128, 70),
            (180, 85),
            (165, 150),
            (128, 190),
            (91, 150),
            (76, 85)
        ]
        draw.polygon(inner_pts, fill=(30, 144, 255, 255))
        
        # Draw a small network node graph in the shield
        # Nodes
        n1 = (128, 90)
        n2 = (95, 140)
        n3 = (161, 140)
        n4 = (128, 170)
        
        # Lines
        draw.line([n1, n2], fill=(255, 255, 255, 255), width=4)
        draw.line([n1, n3], fill=(255, 255, 255, 255), width=4)
        draw.line([n2, n4], fill=(255, 255, 255, 255), width=4)
        draw.line([n3, n4], fill=(255, 255, 255, 255), width=4)
        draw.line([n1, n4], fill=(255, 255, 255, 255), width=4)
        
        # Draw node circles
        for pt in [n1, n2, n3, n4]:
            draw.ellipse([pt[0]-8, pt[1]-8, pt[0]+8, pt[1]+8], fill=(166, 227, 161, 255), outline=(255, 255, 255, 255), width=2)
            
        img.save(filepath, 'PNG')
        logger.info(f"Default icon generated at {filepath}")
    except Exception as e:
        logger.error(f"Failed to generate default icon using Pillow: {e}")
        # Create a dummy empty file or minimal binary if pillow fails
        try:
            with open(filepath, 'wb') as f:
                f.write(b'')
        except Exception:
            pass
