# Mini Network Monitor

A complete, modern real-time network monitoring application built in Python using **Tkinter** and **psutil**. It provides desktop notifications, live traffic graphing, network socket auditing, historical session reports, and advanced diagnostic utilities.

## Features

### 1. Dashboard Overview
- **Real-Time Data rates**: Live Upload and Download speeds tracking.
- **Connection Diagnostics**: System hostname, local IP address, and public IP detection.
- **Active Sockets**: Total count of active network connection sockets.
- **System Metrics**: Live Windows system uptime details.

### 2. Live Graphing
- **Matplotlib Chart**: Smooth, real-time double line plot displaying traffic history for the last 60 seconds (Upload vs Download speeds).
- **Dynamic Scaling**: Automatically rescales Y axis dynamically to handle traffic bursts.

### 3. Adapters & Interface Auditing
- Lists all physical and logical adapters (Wi-Fi, Ethernet, Loopback) with their status (Connected/Disconnected), MAC Address, IPv4, Netmask, and Broadcast address.

### 4. Active Sockets Auditor
- Searchable and filterable table displaying PID, Process Name, Local Socket, Remote Socket, Protocol (TCP/UDP), and Connection Status.

### 5. Advanced Packet Sniffer (Version 2)
- **Protocol Distribution**: Live counting of TCP, UDP, ICMP, and DNS packets using **Scapy**.
- **Bandwidth usage per Application**: Estimates and attributes sniffed bytes to running processes based on active sockets ports.
- **Suspicious Port Detector**: Monitors and logs connections on ports associated with vulnerabilities (e.g. 21, 23, 445, 3389, 4444).

### 6. Alarm System & Notifications
- Generates warnings when Upload/Download speeds or active connection counts exceed user-defined thresholds.
- Alerts on Internet disconnection/restoration.
- Basic unknown IP auditor checking connections against safe networks.
- Triggers standard Windows chime notifications (`winsound.MessageBeep`) and popup alerts.

### 7. Historical Reports & Statistics
- Calculates max/avg speeds and peak usage hours from stored SQLite sessions database.
- **CSV & PDF Exporters**: Generates professional CSV and PDF summaries including session metrics, history tables, and logged alert events.

### 8. Settings Configurations
- Custom refresh intervals (0.5s, 1s, 2s, 5s).
- Custom threshold constraints.
- Toggle alert sounds and auto-monitoring boot parameters.
- User theme selection (Dark / Light style).

### 9. System Tray Minimization
- Gracefully intercept window closures to minimize application to the Windows Notification Area Tray instead of terminating monitoring loops.

---

## Installation & Running

### Requirements
- **Python 3.12+**
- **WinPcap or Npcap** (Required for the optional Scapy advanced packet sniffer on Windows. If missing, the app will degrade gracefully to monitor baseline rates).

### Steps
1. Clone or open the workspace:
   ```bash
   cd "Mini Network Monitor"
   ```

2. Install python dependencies:
   ```bash
   py -m pip install -r requirements.txt
   ```

3. Start the application:
   ```bash
   py main.py
   ```

---

## Folder Structure

```
Mini-Network-Monitor/
│
├── main.py              # Tkinter UI shell & Sidebar tabs controller
├── monitor.py           # Background monitoring thread & metrics computer
├── network.py           # Adapters info & Scapy packet sniffing daemon
├── alerts.py            # Threshold alarms checking & sound alerts
├── database.py          # SQLite database storage & settings persistence
├── charts.py            # Matplotlib canvas configurations
├── utils.py             # Diagnostic tools & formatting helpers
├── requirements.txt     # Python packages dependencies list
├── README.md            # Technical product documentation
├── assets/
│     └── icon.png       # Generated application shield logo
├── logs/
│     └── network.log    # Operational audit log file
└── screenshots/         # Application visual captures
```

## Future Roadmaps (Version 2 Bonus Features)
- [x] Bandwidth usage per application (implemented via port mapping)
- [x] Packet Sniffing (implemented via Scapy backend)
- [x] Suspicious Port connections warning system
- [x] Ping Latency monitor & DNS Lookup tools
- [x] Lightweight Hetzner Speed Test integration
- [x] Dark/Light Theme toggles support
- [x] Minimize-to-Tray system tray integration
- [x] Alert chime sounds
- [x] PDF & CSV reporting engines

## Version
- **Current Stable Version**: 1.2.0

## License
MIT License.
