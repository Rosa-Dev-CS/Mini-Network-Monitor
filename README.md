#  Mini Network Monitor
# 📌 Project Objectives
The primary objective of this project is to build a lightweight yet feature-rich network monitoring application capable of:

* Monitoring live network traffic.
* Displaying upload and download speeds.
* Showing active network connections.
* Tracking network interface details.
* Recording monitoring history.
* Alerting users about unusual network activity.
* Visualizing bandwidth usage with real-time graphs.
* Exporting monitoring reports.



# ✨ Features

## Dashboard

* Modern dark-themed interface
* Current IP Address
* Hostname
* Internet connection status
* Upload & Download speed
* System uptime
* Current date and time



## Live Network Monitoring

Updates every second and displays:

* Bytes Sent
* Bytes Received
* Upload Speed
* Download Speed
* Packets Sent
* Packets Received



## Network Interface Information

Displays all available interfaces including:

* Wi-Fi
* Ethernet
* Loopback

For each interface:

* IPv4 Address
* MAC Address
* Netmask
* Broadcast Address
* Connection Status



## Active Connections

Displays:

* PID
* Process Name
* Local Address
* Remote Address
* Port Number
* Protocol
* Connection State

Includes search functionality by:

* Port
* Process
* IP Address



## Real-Time Traffic Graph

Visualizes:

* Upload Speed
* Download Speed

Features:

* Auto-refresh
* Last 60 seconds history
* Embedded Matplotlib charts



## Alert System

Generates alerts for:

* High upload speed
* High download speed
* Excessive active connections
* Internet disconnection
* Unknown IP detection (basic)

Notifications are displayed through popup alerts and logged into the application log file.



## Monitoring History

Stores monitoring data inside SQLite.

Saved Information:

* Timestamp
* Upload Speed
* Download Speed
* Active Connections
* Network Status

Additional Functions:

* View History
* Delete History
* Export CSV



## Statistics

Displays:

* Maximum Download Speed
* Maximum Upload Speed
* Average Network Speed
* Peak Usage Time
* Total Data Sent
* Total Data Received

---

## Settings

Customizable options:

* Refresh Interval
* Upload Alert Threshold
* Download Alert Threshold
* Theme Selection
* Auto Start Monitoring

Settings are saved locally.



## Logging

Automatically records:

* Program Start
* Program Exit
* Alerts
* Errors
* Network Changes

Log File:

```text
logs/network.log
```



## Export Reports

Export monitoring history as CSV including:

* Network Statistics
* Monitoring Sessions
* Alert Records


# 🏗️ Project Architecture

```text
Mini-Network-Monitor/
│
├── main.py
├── monitor.py
├── network.py
├── alerts.py
├── database.py
├── charts.py
├── utils.py
├── requirements.txt
├── README.md
│
├── assets/
│     └── icon.png
│
├── logs/
│     └── network.log
│
└── screenshots/
```



# 🛠️ Technologies Used

| Technology         | Purpose                     |
| ------------------ | --------------------------- |
| Python 3.12+       | Core Programming            |
| Tkinter            | Desktop GUI                 |
| psutil             | Network & System Monitoring |
| socket             | IP and Host Information     |
| threading          | Background Monitoring       |
| matplotlib         | Live Graphs                 |
| sqlite3            | Database Storage            |
| logging            | Application Logs            |
| datetime           | Timestamp Handling          |
| scapy *(Optional)* | Packet Monitoring           |



# ⚙️ Installation

Clone the repository:

```bash
git clone https://github.com/your-username/Mini-Network-Monitor.git
```

Navigate to the project folder:

```bash
cd Mini-Network-Monitor
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
python main.py
```



# 📦 Required Libraries

```text
psutil
matplotlib
scapy
```

Install them manually if required:

```bash
pip install psutil matplotlib scapy
```


# 📸 Screenshots

Add screenshots of the application here after running the project.

Suggested screenshots:

* Dashboard
* Network Interfaces
* Active Connections
* Real-Time Graph
* Statistics
* Monitoring History
* Settings Window



# 🚀 Version 2 Roadmap

Future enhancements include:

* Bandwidth usage per application
* Packet Capture using Scapy
* Suspicious Port Detection
* Ping Latency Monitor
* DNS Lookup Tool
* Public IP Detection
* Internet Speed Test Integration
* Light & Dark Theme Toggle
* Export Reports as PDF
* System Tray Support
* Minimize to Tray
* Notification Sounds
* Search & Filter Active Connections
* Real-Time Connection Counter
* Automatic Updates
* Email Alert Notifications
* Remote Monitoring Support



# 📊 Learning Outcomes

This project demonstrates practical experience with:

* Computer Networking
* Network Traffic Analysis
* System Monitoring
* Socket Programming
* Process Management
* Python GUI Development
* Object-Oriented Programming
* Multithreading
* SQLite Database Integration
* Logging & Debugging
* Data Visualization
* Exception Handling
* Modular Software Design



# 🎯 Possible Use Cases

* Learning computer networking concepts
* Monitoring home or office network activity
* Educational cybersecurity demonstrations
* Python GUI development practice
* System administration utilities
* Portfolio project for software engineering interviews


# 📈 Future Scope

Potential improvements include:

* Machine Learning–based anomaly detection
* Real-time packet inspection
* Cloud synchronization
* Multi-device monitoring
* REST API integration
* Network topology visualization
* User authentication
* Dashboard customization
* Automated report scheduling
* Cross-platform packaging for Windows, Linux, and macOS



# 🤝 Contributing

Contributions are welcome.

You can improve this project by:

* Fixing bugs
* Adding new features
* Improving documentation
* Enhancing the user interface
* Optimizing performance

Please fork the repository and submit a pull request.


# 📄 License

This project is licensed under the **MIT License**.


# 👩‍💻 Author

**Rosa**

Final-Year B.Tech (Computer Science & Engineering)

Focused on Python, Cybersecurity, Networking, and Software Development.


# ⭐ Support

If you found this project useful, consider giving it a ⭐ on GitHub. Feedback, suggestions, and contributions are always appreciated.
