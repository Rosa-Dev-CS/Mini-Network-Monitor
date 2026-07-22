import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import sys
import time
import csv
import threading
import logging
from datetime import datetime

# Setup directory logs & assets
for path in ["logs", "assets", "screenshots"]:
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(os.path.join("logs", "network.log")),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("NetworkMonitor")
logger.info("Program Start: Mini Network Monitor initialized.")

# Project modules imports
import database
import utils
from monitor import NetworkMonitor
from charts import LiveChart
import network

# Check optional tray support
try:
    import pystray
    from PIL import Image
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False
    logger.warning("Pystray or Pillow not available. Tray support disabled.")

class MiniNetworkMonitorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Mini Network Monitor")
        self.root.geometry("1100x680")
        self.root.minsize(980, 600)
        
        # Initialize SQLite database
        database.init_db()
        
        # Generate default icon if needed
        self.icon_path = os.path.join("assets", "icon.png")
        utils.create_default_icon(self.icon_path)
        
        # Configure app icon if available
        try:
            if os.path.exists(self.icon_path):
                img = tk.PhotoImage(file=self.icon_path)
                self.root.iconphoto(False, img)
        except Exception as e:
            logger.debug(f"Failed to set window icon: {e}")
            
        # UI State variables
        self.current_theme = database.get_setting("theme", "Dark")
        self.current_tab = "Dashboard"
        
        # Load color system based on settings
        self.setup_colors()
        
        # Network monitoring backend instance
        # Note: UI alert callback must be thread-safe
        self.monitor = NetworkMonitor(ui_alert_callback=self.queue_alert_notification)
        
        # Tray variables
        self.tray_icon = None
        self.is_minimized_to_tray = False
        
        # Alert queue for UI main loop consumption
        self.alert_queue = []
        self.alert_lock = threading.Lock()
        
        # Apply standard styles
        self.setup_styles()
        
        # Create structural layout
        self.create_layout()
        
        # Set close protocol to minimize to tray
        self.root.protocol("WM_DELETE_WINDOW", self.on_window_close)
        
        # Load settings form variables
        self.load_settings_variables()
        
        # Start monitoring if configured
        if database.get_setting("auto_start", "1") == "1":
            self.monitor.start()
            self.status_bar_monitor_lbl.config(text="Monitoring: Running", fg=self.colors["success"])
        else:
            self.status_bar_monitor_lbl.config(text="Monitoring: Paused", fg=self.colors["warning"])
            
        # Start diagnostic updates
        self.schedule_diagnostics_update()
        
        # Start primary periodic update loop (1 second tick)
        self.root.after(100, self.periodic_ui_update)

    def setup_colors(self):
        """Initializes color system configurations for dark/light themes."""
        if self.current_theme == "Dark":
            self.colors = {
                "bg": "#1E1E2E",
                "sidebar_bg": "#11111B",
                "card_bg": "#252538",
                "card_border": "#3A3A54",
                "text": "#CDD6F4",
                "subtext": "#A6ADC8",
                "accent": "#89B4FA",
                "success": "#A6E3A1",
                "danger": "#F38BA8",
                "warning": "#F9E2AF",
                "white": "#FFFFFF"
            }
        else:
            # Light theme
            self.colors = {
                "bg": "#F5F6F8",
                "sidebar_bg": "#FFFFFF",
                "card_bg": "#FFFFFF",
                "card_border": "#E5E5EA",
                "text": "#1E1E2E",
                "subtext": "#6C757D",
                "accent": "#007AFF",
                "success": "#28A745",
                "danger": "#DC3545",
                "warning": "#FFC107",
                "white": "#1E1E2E"
            }

    def setup_styles(self):
        """Configures ttk styles for treeview, tabs, and scrollbars."""
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        bg_color = self.colors["card_bg"]
        fg_color = self.colors["text"]
        accent_color = self.colors["accent"]
        header_bg = self.colors["sidebar_bg"]
        
        # Configure treeview styling
        self.style.configure(
            "Treeview",
            background=bg_color,
            foreground=fg_color,
            fieldbackground=bg_color,
            rowheight=26,
            borderwidth=0,
            font=("Segoe UI", 9)
        )
        self.style.map(
            "Treeview",
            background=[('selected', self.colors["card_border"])],
            foreground=[('selected', accent_color)]
        )
        
        self.style.configure(
            "Treeview.Heading",
            background=header_bg,
            foreground=accent_color,
            borderwidth=1,
            bordercolor=self.colors["card_border"],
            font=("Segoe UI", 9, "bold")
        )

    def create_layout(self):
        """Assembles the sidebar navigation and content frames."""
        self.root.config(bg=self.colors["bg"])
        
        # --- LEFT SIDEBAR PANEL ---
        self.sidebar = tk.Frame(self.root, bg=self.colors["sidebar_bg"], width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        
        # Application Brand Header
        self.brand_frame = tk.Frame(self.sidebar, bg=self.colors["sidebar_bg"], pady=20)
        self.brand_frame.pack(fill="x")
        
        self.brand_lbl = tk.Label(
            self.brand_frame, 
            text="🌐 Mini Net Monitor", 
            font=("Segoe UI", 13, "bold"), 
            bg=self.colors["sidebar_bg"], 
            fg=self.colors["accent"]
        )
        self.brand_lbl.pack()
        
        self.sidebar_sep = tk.Frame(self.sidebar, height=1, bg=self.colors["card_border"])
        self.sidebar_sep.pack(fill="x", padx=15, pady=5)
        
        # Navigation Buttons list
        self.nav_buttons = {}
        nav_items = [
            ("Dashboard", "📊 Dashboard"),
            ("Interfaces", "🔌 Interfaces"),
            ("Connections", "🔗 Connections"),
            ("History", "📅 History & Stats"),
            ("Diagnostics", "🛠️ Diagnostics"),
            ("PacketSniffer", "📦 Packet Sniffer"),
            ("Settings", "⚙️ Settings")
        ]
        
        # Layout navigation buttons in sidebar
        for key, label in nav_items:
            # We create a container frame to show an active indicator bar on the left
            btn_frame = tk.Frame(self.sidebar, bg=self.colors["sidebar_bg"], height=40)
            btn_frame.pack(fill="x", padx=5, pady=2)
            btn_frame.pack_propagate(False)
            
            indicator = tk.Frame(btn_frame, width=4, bg=self.colors["sidebar_bg"])
            indicator.pack(side="left", fill="y")
            
            btn = tk.Button(
                btn_frame,
                text=label,
                font=("Segoe UI", 10),
                bg=self.colors["sidebar_bg"],
                fg=self.colors["text"],
                bd=0,
                activebackground=self.colors["card_border"],
                activeforeground=self.colors["accent"],
                anchor="w",
                padx=15,
                command=lambda k=key: self.show_tab(k)
            )
            btn.pack(side="left", fill="both", expand=True)
            
            # Setup hover micro-animations
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg=self.colors["card_border"]))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg=self.colors["sidebar_bg"]) if self.current_tab != key else None)
            
            self.nav_buttons[key] = {
                "frame": btn_frame,
                "button": btn,
                "indicator": indicator
            }
            
        # System status card at the bottom of sidebar
        # Let's use clean layout
        self.sidebar_status_frame = tk.Frame(self.sidebar, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        self.sidebar_status_frame.config(highlightbackground=self.colors["card_border"])
        self.sidebar_status_frame.pack(side="bottom", fill="x", padx=10, pady=15)
        
        self.sidebar_status_title = tk.Label(
            self.sidebar_status_frame, 
            text="SYSTEM METRICS", 
            font=("Segoe UI", 8, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["subtext"]
        )
        self.sidebar_status_title.pack(anchor="w", padx=8, pady=4)
        
        self.sidebar_uptime_lbl = tk.Label(
            self.sidebar_status_frame, 
            text="Uptime: Fetching...", 
            font=("Segoe UI", 8), 
            bg=self.colors["card_bg"], 
            fg=self.colors["text"]
        )
        self.sidebar_uptime_lbl.pack(anchor="w", padx=8, pady=2)
        
        # --- RIGHT CONTENT CONTAINER PANEL ---
        self.content_container = tk.Frame(self.root, bg=self.colors["bg"])
        self.content_container.pack(side="left", fill="both", expand=True)
        
        # TOP HEADER STATUS BAR
        self.top_bar = tk.Frame(self.content_container, bg=self.colors["sidebar_bg"], height=45)
        self.top_bar.pack(fill="x")
        self.top_bar.pack_propagate(False)
        
        self.page_title_lbl = tk.Label(
            self.top_bar, 
            text="Dashboard Overview", 
            font=("Segoe UI", 11, "bold"), 
            bg=self.colors["sidebar_bg"], 
            fg=self.colors["text"]
        )
        self.page_title_lbl.pack(side="left", padx=15)
        
        # Top-right quick indicators
        self.status_bar_internet_lbl = tk.Label(
            self.top_bar, 
            text="● Internet: Checking", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.colors["sidebar_bg"], 
            fg=self.colors["warning"]
        )
        self.status_bar_internet_lbl.pack(side="right", padx=15)
        
        self.status_bar_monitor_lbl = tk.Label(
            self.top_bar, 
            text="● Monitoring: Running", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.colors["sidebar_bg"], 
            fg=self.colors["success"]
        )
        self.status_bar_monitor_lbl.pack(side="right", padx=10)
        
        self.header_sep = tk.Frame(self.content_container, height=1, bg=self.colors["card_border"])
        self.header_sep.pack(fill="x")
        
        # CREATE PANELS
        self.panels = {}
        
        # Create all frames
        for key, _ in nav_items:
            frame = tk.Frame(self.content_container, bg=self.colors["bg"])
            self.panels[key] = frame
            
        self.build_dashboard_panel()
        self.build_interfaces_panel()
        self.build_connections_panel()
        self.build_history_panel()
        self.build_diagnostics_frame()
        self.build_packet_sniffer_panel()
        self.build_settings_panel()
        
        # Set default tab
        self.show_tab("Dashboard")

    def show_tab(self, tab_name):
        """Displays the selected panel frame and highlights sidebar button."""
        self.current_tab = tab_name
        
        # Hide all panel frames
        for frame in self.panels.values():
            frame.pack_forget()
            
        # Show selected frame
        self.panels[tab_name].pack(fill="both", expand=True)
        
        # Update sidebar visual styles
        for key, btn_data in self.nav_buttons.items():
            if key == tab_name:
                btn_data["indicator"].config(bg=self.colors["accent"])
                btn_data["button"].config(bg=self.colors["card_border"], fg=self.colors["accent"], font=("Segoe UI", 10, "bold"))
            else:
                btn_data["indicator"].config(bg=self.colors["sidebar_bg"])
                btn_data["button"].config(bg=self.colors["sidebar_bg"], fg=self.colors["text"], font=("Segoe UI", 10))
                
        # Set top page title
        title_map = {
            "Dashboard": "Dashboard Overview",
            "Interfaces": "Network Adapters",
            "Connections": "Active TCP/UDP Network Sockets",
            "History": "Monitoring History & Session Reports",
            "Diagnostics": "Network Diagnostic Utility Tools",
            "PacketSniffer": "Live Advanced Packet sniffer",
            "Settings": "Application Settings & Notification Alerts Configuration"
        }
        self.page_title_lbl.config(text=title_map.get(tab_name, tab_name))
        
        # Action updates on panel activation
        if tab_name == "Interfaces":
            self.refresh_interfaces_tab()
        elif tab_name == "History":
            self.refresh_history_tab()

    # ==========================================
    # --- PANEL CONSTRUCTORS ---
    # ==========================================

    def build_dashboard_panel(self):
        """Constructs the primary dashboard view: stats cards, chart, and basic host info."""
        frame = self.panels["Dashboard"]
        frame.columnconfigure((0, 1, 2, 3), weight=1)
        frame.rowconfigure(1, weight=1)
        
        # 1. Row of 4 Metric Cards
        self.cards = {}
        card_titles = [
            ("download", "DOWNLOAD SPEED", "0.0 B/s", self.colors["success"]),
            ("upload", "UPLOAD SPEED", "0.0 B/s", self.colors["danger"]),
            ("connections", "ACTIVE SOCKETS", "0", self.colors["accent"]),
            ("ping", "PING LATENCY", "Checking...", self.colors["warning"])
        ]
        
        for idx, (key, title, val, color) in enumerate(card_titles):
            c_frame = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
            c_frame.config(highlightbackground=self.colors["card_border"])
            c_frame.grid(row=0, column=idx, padx=12, pady=15, sticky="nsew")
            
            lbl_title = tk.Label(c_frame, text=title, font=("Segoe UI", 8, "bold"), bg=self.colors["card_bg"], fg=self.colors["subtext"])
            lbl_title.pack(anchor="w", padx=12, pady=(10, 2))
            
            lbl_val = tk.Label(c_frame, text=val, font=("Segoe UI", 15, "bold"), bg=self.colors["card_bg"], fg=color)
            lbl_val.pack(anchor="w", padx=12, pady=(0, 10))
            
            self.cards[key] = lbl_val

        # 2. Live Chart Panel Frame
        chart_container = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        chart_container.config(highlightbackground=self.colors["card_border"])
        chart_container.grid(row=1, column=0, columnspan=4, padx=12, pady=(0, 12), sticky="nsew")
        
        # Embed Matplotlib Canvas
        self.live_chart = LiveChart(chart_container)
        self.live_chart.get_widget().pack(fill="both", expand=True, padx=10, pady=10)
        
        # 3. Bottom Information Cards (IP details & Host specs)
        bottom_frame = tk.Frame(frame, bg=self.colors["bg"])
        bottom_frame.grid(row=2, column=0, columnspan=4, padx=12, pady=(0, 15), sticky="ew")
        bottom_frame.columnconfigure((0, 1), weight=1)
        
        # Host/Device Details
        h_card = tk.Frame(bottom_frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        h_card.config(highlightbackground=self.colors["card_border"])
        h_card.pack(side="left", fill="both", expand=True, padx=(0, 6))
        
        self.lbl_host_info = tk.Label(
            h_card, 
            text=f"💻 Hostname: {utils.get_hostname()}   |   🔌 Local IP: {utils.get_local_ip()}", 
            font=("Segoe UI", 9), 
            bg=self.colors["card_bg"], 
            fg=self.colors["text"]
        )
        self.lbl_host_info.pack(padx=15, pady=12, anchor="w")
        
        # Public IP details
        p_card = tk.Frame(bottom_frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        p_card.config(highlightbackground=self.colors["card_border"])
        p_card.pack(side="right", fill="both", expand=True, padx=(6, 0))
        
        self.lbl_pub_ip = tk.Label(
            p_card, 
            text="🌐 Public IP: Fetching...", 
            font=("Segoe UI", 9), 
            bg=self.colors["card_bg"], 
            fg=self.colors["text"]
        )
        self.lbl_pub_ip.pack(padx=15, pady=12, anchor="w")

    def build_interfaces_panel(self):
        """Constructs the network interfaces panel view."""
        frame = self.panels["Interfaces"]
        
        # Title & instructions
        title_lbl = tk.Label(
            frame, 
            text="Detected Network Adapters & Status", 
            font=("Segoe UI", 12, "bold"), 
            bg=self.colors["bg"], 
            fg=self.colors["text"]
        )
        title_lbl.pack(anchor="w", padx=15, pady=(15, 5))
        
        # Scrollable container for list of cards
        self.if_canvas = tk.Canvas(frame, bg=self.colors["bg"], bd=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.if_canvas.yview)
        
        self.if_scroll_frame = tk.Frame(self.if_canvas, bg=self.colors["bg"])
        self.if_scroll_frame.bind(
            "<Configure>", 
            lambda e: self.if_canvas.configure(scrollregion=self.if_canvas.bbox("all"))
        )
        
        self.if_canvas.create_window((0, 0), window=self.if_scroll_frame, anchor="nw", width=800)
        self.if_canvas.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        self.if_canvas.pack(fill="both", expand=True, padx=15, pady=10)

    def build_connections_panel(self):
        """Constructs the active socket connections panel (with search and table)."""
        frame = self.panels["Connections"]
        
        # Top toolbar search controls
        ctrl_frame = tk.Frame(frame, bg=self.colors["bg"])
        ctrl_frame.pack(fill="x", padx=15, pady=10)
        
        search_lbl = tk.Label(ctrl_frame, text="🔍 Search:", font=("Segoe UI", 9), bg=self.colors["bg"], fg=self.colors["text"])
        search_lbl.pack(side="left", padx=(0, 5))
        
        self.conn_search_var = tk.StringVar()
        self.conn_search_var.trace_add("write", lambda *args: self.filter_connections_table())
        
        search_entry = tk.Entry(
            ctrl_frame, 
            textvariable=self.conn_search_var, 
            bg=self.colors["card_bg"], 
            fg=self.colors["text"], 
            insertbackground=self.colors["text"],
            bd=1, 
            relief="solid",
            width=30,
            font=("Segoe UI", 9)
        )
        search_entry.pack(side="left", padx=5)
        
        clear_btn = tk.Button(
            ctrl_frame, 
            text="Clear", 
            command=lambda: self.conn_search_var.set(""), 
            bg=self.colors["card_bg"], 
            fg=self.colors["text"], 
            bd=0, 
            padx=10, 
            activebackground=self.colors["card_border"]
        )
        clear_btn.pack(side="left", padx=5)
        
        # Refresh connections list button
        refresh_btn = tk.Button(
            ctrl_frame, 
            text="🔄 Force Refresh", 
            command=self.refresh_connections_list, 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"], 
            bd=0, 
            padx=12, 
            font=("Segoe UI", 9, "bold"),
            activebackground=self.colors["card_border"]
        )
        refresh_btn.pack(side="right")
        
        # Socket Treeview Table
        table_frame = tk.Frame(frame, bg=self.colors["card_bg"])
        table_frame.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        
        cols = ("PID", "Process Name", "Local Socket", "Remote Socket", "Protocol", "Status")
        self.conn_tree = ttk.Treeview(table_frame, columns=cols, show="headings")
        
        # Layout headers and sizes
        col_widths = {
            "PID": 70,
            "Process Name": 180,
            "Local Socket": 200,
            "Remote Socket": 200,
            "Protocol": 70,
            "Status": 100
        }
        for col in cols:
            self.conn_tree.heading(col, text=col)
            self.conn_tree.column(col, width=col_widths[col], anchor="center" if col in ("PID", "Protocol", "Status") else "w")
            
        tree_scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.conn_tree.yview)
        self.conn_tree.configure(yscrollcommand=tree_scrollbar.set)
        
        self.conn_tree.pack(side="left", fill="both", expand=True)
        tree_scrollbar.pack(side="right", fill="y")
        
        # Footer displaying socket statistics
        self.conn_footer_lbl = tk.Label(
            frame, 
            text="Total Connections: 0   |   TCP: 0   |   UDP: 0", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.colors["bg"], 
            fg=self.colors["subtext"]
        )
        self.conn_footer_lbl.pack(anchor="w", padx=15, pady=(0, 15))

    def build_history_panel(self):
        """Constructs the History table, peak diagnostics report card, and CSV/PDF exporters."""
        frame = self.panels["History"]
        frame.columnconfigure((0, 1), weight=1)
        frame.rowconfigure(1, weight=1)
        
        # 1. Summary Statistics Report Card (Grid Row 0)
        self.stats_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        self.stats_card.config(highlightbackground=self.colors["card_border"])
        self.stats_card.grid(row=0, column=0, columnspan=2, padx=15, pady=15, sticky="ew")
        
        self.stats_title = tk.Label(
            self.stats_card, 
            text="📊 TODAY'S TRAFFIC STATISTICS", 
            font=("Segoe UI", 10, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"]
        )
        self.stats_title.pack(anchor="w", padx=15, pady=(10, 5))
        
        self.stats_grid_frame = tk.Frame(self.stats_card, bg=self.colors["card_bg"])
        self.stats_grid_frame.pack(fill="x", padx=15, pady=(0, 10))
        self.stats_grid_frame.columnconfigure((0, 1, 2), weight=1)
        
        self.stat_labels = {}
        stat_items = [
            ("max_down", "Peak Download", "0.0 KB/s"),
            ("max_up", "Peak Upload", "0.0 KB/s"),
            ("avg_speed", "Avg Speed (D / U)", "0.0 / 0.0 KB/s"),
            ("total_recv", "Total Received", "0.0 MB"),
            ("total_sent", "Total Sent", "0.0 MB"),
            ("peak_time", "Peak Usage Hour", "N/A")
        ]
        
        # Layout statistics inside stats card grid
        for idx, (key, label, val) in enumerate(stat_items):
            r = idx // 3
            c = idx % 3
            lbl_block = tk.Label(
                self.stats_grid_frame,
                text=f"{label}: {val}",
                font=("Segoe UI", 9),
                bg=self.colors["card_bg"],
                fg=self.colors["text"],
                anchor="w"
            )
            lbl_block.grid(row=r, column=c, padx=10, pady=4, sticky="w")
            self.stat_labels[key] = lbl_block

        # 2. History table (Grid Row 1)
        table_container = tk.Frame(frame, bg=self.colors["card_bg"])
        table_container.grid(row=1, column=0, columnspan=2, padx=15, pady=(0, 10), sticky="nsew")
        
        cols = ("Timestamp", "Download Speed", "Upload Speed", "Active Connections", "Status")
        self.history_tree = ttk.Treeview(table_container, columns=cols, show="headings")
        
        col_widths = {
            "Timestamp": 180,
            "Download Speed": 140,
            "Upload Speed": 140,
            "Active Connections": 140,
            "Status": 110
        }
        for col in cols:
            self.history_tree.heading(col, text=col)
            self.history_tree.column(col, width=col_widths[col], anchor="center")
            
        history_scrollbar = ttk.Scrollbar(table_container, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=history_scrollbar.set)
        
        self.history_tree.pack(side="left", fill="both", expand=True)
        history_scrollbar.pack(side="right", fill="y")
        
        # 3. Exporter Actions Toolbars (Grid Row 2)
        action_frame = tk.Frame(frame, bg=self.colors["bg"])
        action_frame.grid(row=2, column=0, columnspan=2, padx=15, pady=(5, 15), sticky="ew")
        
        btn_del = tk.Button(
            action_frame,
            text="🗑️ Delete History Logs",
            command=self.confirm_clear_history,
            bg=self.colors["card_bg"],
            fg=self.colors["danger"],
            bd=0,
            padx=12,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            activebackground=self.colors["card_border"]
        )
        btn_del.pack(side="left")
        
        btn_pdf = tk.Button(
            action_frame,
            text="📄 Export PDF Report",
            command=self.export_report_pdf,
            bg=self.colors["card_bg"],
            fg=self.colors["text"],
            bd=0,
            padx=15,
            pady=6,
            font=("Segoe UI", 9),
            activebackground=self.colors["card_border"]
        )
        btn_pdf.pack(side="right", padx=(5, 0))
        
        btn_csv = tk.Button(
            action_frame,
            text="📊 Export CSV Table",
            command=self.export_report_csv,
            bg=self.colors["card_bg"],
            fg=self.colors["accent"],
            bd=0,
            padx=15,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            activebackground=self.colors["card_border"]
        )
        btn_csv.pack(side="right")

    def build_diagnostics_frame(self):
        """Constructs tools page for Ping, DNS resolutions, and quick speed testing."""
        frame = self.panels["Diagnostics"]
        frame.columnconfigure((0, 1), weight=1)
        
        # Left card: Ping Utility
        ping_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        ping_card.config(highlightbackground=self.colors["card_border"])
        ping_card.grid(row=0, column=0, padx=15, pady=15, sticky="nsew")
        
        lbl_ping = tk.Label(
            ping_card, 
            text="📡 Ping Latency Tester", 
            font=("Segoe UI", 10, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"]
        )
        lbl_ping.pack(anchor="w", padx=15, pady=(15, 8))
        
        ping_input_frame = tk.Frame(ping_card, bg=self.colors["card_bg"])
        ping_input_frame.pack(fill="x", padx=15, pady=5)
        
        self.ping_host_var = tk.StringVar(value="8.8.8.8")
        ping_entry = tk.Entry(
            ping_input_frame, 
            textvariable=self.ping_host_var, 
            bg=self.colors["bg"], 
            fg=self.colors["text"],
            insertbackground=self.colors["text"], 
            bd=1, 
            relief="solid", 
            font=("Segoe UI", 9)
        )
        ping_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=3)
        
        self.ping_btn = tk.Button(
            ping_input_frame, 
            text="Run Ping", 
            command=self.run_ping_tool, 
            bg=self.colors["card_border"], 
            fg=self.colors["text"],
            bd=0,
            padx=12,
            font=("Segoe UI", 9, "bold")
        )
        self.ping_btn.pack(side="right")
        
        self.ping_result_text = tk.Text(
            ping_card, 
            height=12, 
            bg=self.colors["bg"], 
            fg=self.colors["text"], 
            bd=1, 
            relief="solid", 
            font=("Consolas", 8)
        )
        self.ping_result_text.pack(fill="both", expand=True, padx=15, pady=12)

        # Right card: DNS Lookup Tool & Speed Test
        right_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        right_card.config(highlightbackground=self.colors["card_border"])
        right_card.grid(row=0, column=1, padx=15, pady=15, sticky="nsew")
        
        lbl_dns = tk.Label(
            right_card, 
            text="🔍 DNS Hostname Lookup", 
            font=("Segoe UI", 10, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"]
        )
        lbl_dns.pack(anchor="w", padx=15, pady=(15, 8))
        
        dns_input_frame = tk.Frame(right_card, bg=self.colors["card_bg"])
        dns_input_frame.pack(fill="x", padx=15, pady=5)
        
        self.dns_host_var = tk.StringVar(value="google.com")
        dns_entry = tk.Entry(
            dns_input_frame, 
            textvariable=self.dns_host_var, 
            bg=self.colors["bg"], 
            fg=self.colors["text"],
            insertbackground=self.colors["text"], 
            bd=1, 
            relief="solid", 
            font=("Segoe UI", 9)
        )
        dns_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=3)
        
        self.dns_btn = tk.Button(
            dns_input_frame, 
            text="Lookup", 
            command=self.run_dns_tool, 
            bg=self.colors["card_border"], 
            fg=self.colors["text"],
            bd=0,
            padx=12,
            font=("Segoe UI", 9, "bold")
        )
        self.dns_btn.pack(side="right")
        
        self.dns_result_text = tk.Text(
            right_card, 
            height=6, 
            bg=self.colors["bg"], 
            fg=self.colors["text"], 
            bd=1, 
            relief="solid", 
            font=("Consolas", 8)
        )
        self.dns_result_text.pack(fill="x", padx=15, pady=(5, 12))
        
        # Speed Test section inside the right card
        speed_separator = tk.Frame(right_card, height=1, bg=self.colors["card_border"])
        speed_separator.pack(fill="x", padx=15, pady=5)
        
        lbl_speed = tk.Label(
            right_card, 
            text="⚡ Bandwidth Speed Test", 
            font=("Segoe UI", 10, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["success"]
        )
        lbl_speed.pack(anchor="w", padx=15, pady=(10, 5))
        
        speed_btn_frame = tk.Frame(right_card, bg=self.colors["card_bg"])
        speed_btn_frame.pack(fill="x", padx=15, pady=5)
        
        self.speedtest_btn = tk.Button(
            speed_btn_frame, 
            text="Run Speed Test", 
            command=self.run_speedtest_tool, 
            bg=self.colors["card_border"], 
            fg=self.colors["success"],
            bd=0,
            padx=15,
            pady=4,
            font=("Segoe UI", 9, "bold")
        )
        self.speedtest_btn.pack(side="left")
        
        self.speedtest_result_lbl = tk.Label(
            speed_btn_frame, 
            text="Idle (Hetzner Speed Test)", 
            font=("Segoe UI", 9), 
            bg=self.colors["card_bg"], 
            fg=self.colors["text"]
        )
        self.speedtest_result_lbl.pack(side="left", padx=12)

    def build_packet_sniffer_panel(self):
        """Constructs packet sniffing control views, protocol metrics, and suspicious activity logs."""
        frame = self.panels["PacketSniffer"]
        frame.columnconfigure((0, 1), weight=1)
        frame.rowconfigure(1, weight=1)
        
        # Control row
        ctrl_frame = tk.Frame(frame, bg=self.colors["bg"])
        ctrl_frame.grid(row=0, column=0, columnspan=2, padx=15, pady=10, sticky="ew")
        
        self.sniffer_status_lbl = tk.Label(
            ctrl_frame, 
            text="Sniffer status: Active (Scapy background sniffer running)", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.colors["bg"], 
            fg=self.colors["success"]
        )
        self.sniffer_status_lbl.pack(side="left")
        
        # 1. Left Card: Protocol Traffic Breakdown
        left_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        left_card.config(highlightbackground=self.colors["card_border"])
        left_card.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        
        lbl_proto = tk.Label(
            left_card, 
            text="📦 Packets Protocol Distribution", 
            font=("Segoe UI", 10, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"]
        )
        lbl_proto.pack(anchor="w", padx=15, pady=(15, 8))
        
        self.proto_labels = {}
        proto_keys = [
            ("total", "Total Packets", self.colors["text"]),
            ("tcp", "TCP Packets", self.colors["accent"]),
            ("udp", "UDP Packets", self.colors["success"]),
            ("icmp", "ICMP Packets", self.colors["warning"]),
            ("dns", "DNS Queries (UDP:53)", self.colors["accent"]),
            ("other", "Other/Unknown Protocols", self.colors["subtext"])
        ]
        
        for key, text, color in proto_keys:
            p_lbl_frame = tk.Frame(left_card, bg=self.colors["card_bg"])
            p_lbl_frame.pack(fill="x", padx=20, pady=4)
            
            lbl_desc = tk.Label(p_lbl_frame, text=text, font=("Segoe UI", 9), bg=self.colors["card_bg"], fg=self.colors["text"])
            lbl_desc.pack(side="left")
            
            lbl_val = tk.Label(p_lbl_frame, text="0", font=("Segoe UI", 10, "bold"), bg=self.colors["card_bg"], fg=color)
            lbl_val.pack(side="right")
            
            self.proto_labels[key] = lbl_val

        # 2. Right Card: Process Bandwidth Rates (V2 implementation)
        right_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        right_card.config(highlightbackground=self.colors["card_border"])
        right_card.grid(row=1, column=1, padx=15, pady=(0, 15), sticky="nsew")
        
        lbl_bw = tk.Label(
            right_card, 
            text="🔥 Bandwidth Usage per Application (Estimates)", 
            font=("Segoe UI", 10, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"]
        )
        lbl_bw.pack(anchor="w", padx=15, pady=(15, 8))
        
        table_container = tk.Frame(right_card, bg=self.colors["card_bg"])
        table_container.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        
        cols = ("Process Name", "Data Sent", "Data Received", "Total Traffic")
        self.bw_tree = ttk.Treeview(table_container, columns=cols, show="headings", height=8)
        
        col_widths = {
            "Process Name": 160,
            "Data Sent": 90,
            "Data Received": 90,
            "Total Traffic": 90
        }
        for col in cols:
            self.bw_tree.heading(col, text=col)
            self.bw_tree.column(col, width=col_widths[col], anchor="center")
            
        bw_scrollbar = ttk.Scrollbar(table_container, orient="vertical", command=self.bw_tree.yview)
        self.bw_tree.configure(yscrollcommand=bw_scrollbar.set)
        
        self.bw_tree.pack(side="left", fill="both", expand=True)
        bw_scrollbar.pack(side="right", fill="y")

        # 3. Row 2: Suspicious Port Warnings logs
        suspicious_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        suspicious_card.config(highlightbackground=self.colors["card_border"])
        suspicious_card.grid(row=2, column=0, columnspan=2, padx=15, pady=(0, 15), sticky="ew")
        
        lbl_susp = tk.Label(
            suspicious_card, 
            text="⚠️ Suspicious Port Connection Activities (V2 Detector)", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["danger"]
        )
        lbl_susp.pack(anchor="w", padx=15, pady=(10, 2))
        
        table_container2 = tk.Frame(suspicious_card, bg=self.colors["card_bg"])
        table_container2.pack(fill="x", padx=15, pady=(0, 10))
        
        cols2 = ("Timestamp", "Process", "Port", "Direction", "Description")
        self.susp_tree = ttk.Treeview(table_container2, columns=cols2, show="headings", height=4)
        
        col_widths2 = {
            "Timestamp": 140,
            "Process": 150,
            "Port": 70,
            "Direction": 80,
            "Description": 320
        }
        for col in cols2:
            self.susp_tree.heading(col, text=col)
            self.susp_tree.column(col, width=col_widths2[col], anchor="center" if col in ("Port", "Direction") else "w")
            
        self.susp_tree.pack(fill="x")

    def build_settings_panel(self):
        """Constructs Configuration options: intervals, thresholds, themes."""
        frame = self.panels["Settings"]
        
        # General Settings Form Frame
        form_card = tk.Frame(frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
        form_card.config(highlightbackground=self.colors["card_border"])
        form_card.pack(fill="both", expand=True, padx=20, pady=20)
        
        lbl_settings = tk.Label(
            form_card, 
            text="Configuration & Alarm Thresholds Settings", 
            font=("Segoe UI", 12, "bold"), 
            bg=self.colors["card_bg"], 
            fg=self.colors["accent"]
        )
        lbl_settings.pack(anchor="w", padx=25, pady=(20, 15))
        
        # Helper to output form rows layout
        def create_form_row(label_text, widget, description_text=""):
            row = tk.Frame(form_card, bg=self.colors["card_bg"])
            row.pack(fill="x", padx=25, pady=8)
            
            lbl = tk.Label(row, text=label_text, font=("Segoe UI", 10), bg=self.colors["card_bg"], fg=self.colors["text"], width=22, anchor="w")
            lbl.pack(side="left")
            
            widget.pack(side="left", padx=10)
            
            if description_text:
                desc = tk.Label(row, text=description_text, font=("Segoe UI", 8), bg=self.colors["card_bg"], fg=self.colors["subtext"])
                desc.pack(side="left", padx=10)
                
            return row

        # Refresh Interval Option Menu
        self.opt_interval_var = tk.StringVar()
        opt_interval = ttk.OptionMenu(form_card, self.opt_interval_var, "1.0", "0.5", "1.0", "2.0", "5.0")
        create_form_row("Refresh Interval (seconds):", opt_interval, "Defines UI monitoring tick intervals.")
        
        # Download speed threshold input
        self.ent_down_threshold_var = tk.StringVar()
        ent_down = tk.Entry(form_card, textvariable=self.ent_down_threshold_var, bg=self.colors["bg"], fg=self.colors["text"], insertbackground=self.colors["text"], bd=1, relief="solid", width=12)
        create_form_row("Download Alarm (MB/s):", ent_down, "Triggers warnings if download rate exceeds this value.")
        
        # Upload speed threshold input
        self.ent_up_threshold_var = tk.StringVar()
        ent_up = tk.Entry(form_card, textvariable=self.ent_up_threshold_var, bg=self.colors["bg"], fg=self.colors["text"], insertbackground=self.colors["text"], bd=1, relief="solid", width=12)
        create_form_row("Upload Alarm (MB/s):", ent_up, "Triggers warnings if upload rate exceeds this value.")
        
        # Active connections count threshold input
        self.ent_conn_threshold_var = tk.StringVar()
        ent_conn = tk.Entry(form_card, textvariable=self.ent_conn_threshold_var, bg=self.colors["bg"], fg=self.colors["text"], insertbackground=self.colors["text"], bd=1, relief="solid", width=12)
        create_form_row("Max Sockets Limit:", ent_conn, "Triggers warnings if active connection count exceeds this.")
        
        # Sounds alerts toggle
        self.chk_sounds_var = tk.IntVar()
        chk_sounds = tk.Checkbutton(form_card, variable=self.chk_sounds_var, bg=self.colors["card_bg"], activebackground=self.colors["card_bg"], selectcolor=self.colors["bg"])
        create_form_row("Enable Notification Sounds:", chk_sounds, "Toggle standard chimes during alerts.")
        
        # Auto start monitor toggle
        self.chk_autostart_var = tk.IntVar()
        chk_autostart = tk.Checkbutton(form_card, variable=self.chk_autostart_var, bg=self.colors["card_bg"], activebackground=self.colors["card_bg"], selectcolor=self.colors["bg"])
        create_form_row("Auto Start Monitoring:", chk_autostart, "Launches background threads automatically on app load.")
        
        # Light/Dark Theme dropdown
        self.opt_theme_var = tk.StringVar()
        opt_theme = ttk.OptionMenu(form_card, self.opt_theme_var, self.current_theme, "Dark", "Light")
        create_form_row("User Interface Theme:", opt_theme, "Select app styling aesthetics (Requires Restart).")

        # Save actions button panel
        btn_save = tk.Button(
            form_card,
            text="Save Settings",
            command=self.save_settings_configurations,
            bg=self.colors["card_border"],
            fg=self.colors["accent"],
            bd=0,
            padx=20,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            activebackground=self.colors["card_border"]
        )
        btn_save.pack(side="bottom", anchor="w", padx=25, pady=25)

    def load_settings_variables(self):
        """Loads and binds settings fields with values from database."""
        self.opt_interval_var.set(database.get_setting("refresh_interval", "1.0"))
        self.ent_down_threshold_var.set(database.get_setting("download_threshold", "10.0"))
        self.ent_up_threshold_var.set(database.get_setting("upload_threshold", "5.0"))
        self.ent_conn_threshold_var.set(database.get_setting("max_connections", "150"))
        self.chk_sounds_var.set(int(database.get_setting("sound_alerts", "1")))
        self.chk_autostart_var.set(int(database.get_setting("auto_start", "1")))
        self.opt_theme_var.set(database.get_setting("theme", "Dark"))

    def save_settings_configurations(self):
        """Saves current forms configurations to database and reloads AlertManager parameters."""
        try:
            # Validate numeric entries
            float(self.ent_down_threshold_var.get())
            float(self.ent_up_threshold_var.get())
            int(self.ent_conn_threshold_var.get())
            
            # Commit settings values
            database.save_setting("refresh_interval", self.opt_interval_var.get())
            database.save_setting("download_threshold", self.ent_down_threshold_var.get())
            database.save_setting("upload_threshold", self.ent_up_threshold_var.get())
            database.save_setting("max_connections", self.ent_conn_threshold_var.get())
            database.save_setting("sound_alerts", str(self.chk_sounds_var.get()))
            database.save_setting("auto_start", str(self.chk_autostart_var.get()))
            
            theme_changed = self.opt_theme_var.get() != self.current_theme
            database.save_setting("theme", self.opt_theme_var.get())
            
            # Refresh Alert Manager configurations
            self.monitor.alert_manager.refresh_thresholds()
            
            msg = "Settings saved successfully."
            if theme_changed:
                msg += " Theme changed. Please restart application to load new styles."
                
            messagebox.showinfo("Success", msg)
            logger.info("Application settings saved and updated successfully.")
        except ValueError:
            messagebox.showerror("Error", "Invalid numeric value in threshold inputs.")

    # ==========================================
    # --- DIAGNOSTICS & PACKETS SNIFFER ACTIONS ---
    # ==========================================

    def run_ping_tool(self):
        """Runs threaded ping latency check."""
        host = self.ping_host_var.get().strip()
        if not host:
            return
            
        self.ping_btn.config(state="disabled", text="Pinging...")
        self.ping_result_text.delete("1.0", "end")
        
        def worker():
            self.ping_result_text.insert("end", f"Pinging {host} with 32 bytes of data:\n\n")
            latencies = []
            
            for i in range(4):
                if not self.root.winfo_exists():
                    return
                l = utils.check_ping_latency(host)
                if l >= 0:
                    latencies.append(l)
                    self.ping_result_text.insert("end", f"Reply from {host}: time={l:.1f}ms\n")
                else:
                    self.ping_result_text.insert("end", f"Request timed out.\n")
                time.sleep(0.5)
                
            if not self.root.winfo_exists():
                return
                
            if latencies:
                avg = sum(latencies) / len(latencies)
                self.ping_result_text.insert("end", f"\nPing statistics for {host}:\n")
                self.ping_result_text.insert("end", f"    Packets: Sent = 4, Received = {len(latencies)}, Lost = {4-len(latencies)}\n")
                self.ping_result_text.insert("end", f"Approximate round trip times in milli-seconds:\n")
                self.ping_result_text.insert("end", f"    Minimum = {min(latencies):.1f}ms, Maximum = {max(latencies):.1f}ms, Average = {avg:.1f}ms\n")
            else:
                self.ping_result_text.insert("end", f"\nPing failed: host unreachable.\n")
                
            self.ping_btn.config(state="normal", text="Run Ping")
            
        threading.Thread(target=worker, daemon=True).start()

    def run_dns_tool(self):
        """Runs threaded DNS address lookup resolution."""
        domain = self.dns_host_var.get().strip()
        if not domain:
            return
            
        self.dns_btn.config(state="disabled", text="Resolving...")
        self.dns_result_text.delete("1.0", "end")
        
        def worker():
            ips = utils.dns_lookup(domain)
            if not self.root.winfo_exists():
                return
            if ips:
                self.dns_result_text.insert("end", f"Resolved IP Addresses for: {domain}\n")
                self.dns_result_text.insert("end", "---------------------------------------\n")
                for ip in ips:
                    self.dns_result_text.insert("end", f" ● {ip}\n")
            else:
                self.dns_result_text.insert("end", f"DNS resolution failed for {domain}.\n")
                
            self.dns_btn.config(state="normal", text="Lookup")
            
        threading.Thread(target=worker, daemon=True).start()

    def run_speedtest_tool(self):
        """Asynchronously measures internet download speed by fetching a 1MB file."""
        self.speedtest_btn.config(state="disabled", text="Testing...")
        self.speedtest_result_lbl.config(text="Downloading speed test file (1MB)...", fg=self.colors["warning"])
        
        def worker():
            import urllib.request
            start_time = time.time()
            url = "https://speed.hetzner.de/1MB.bin"
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=12) as response:
                    data = response.read()
                duration = time.time() - start_time
                
                if duration > 0:
                    speed_mbps = (len(data) * 8) / (duration * 1024 * 1024)
                    result_str = f"Speed: {speed_mbps:.2f} Mbps (Download)"
                    color = self.colors["success"]
                else:
                    result_str = "Error calculating speed."
                    color = self.colors["danger"]
            except Exception as e:
                result_str = f"Failed: Host unreachable"
                color = self.colors["danger"]
                logger.error(f"Lightweight Speed Test error: {e}")
                
            if not self.root.winfo_exists():
                return
                
            self.speedtest_result_lbl.config(text=result_str, fg=color)
            self.speedtest_btn.config(state="normal", text="Run Speed Test")
            
        threading.Thread(target=worker, daemon=True).start()

    # ==========================================
    # --- HISTORY DATA & REPORT EXPORTERS ---
    # ==========================================

    def refresh_history_tab(self):
        """Reloads metrics statistics card and historical logs database list."""
        # Calculate stats
        stats = database.get_statistics()
        
        # Load values into labels
        self.stat_labels["max_down"].config(text=f"Peak Download: {utils.format_speed(stats['max_download'] * 1024.0)}")
        self.stat_labels["max_up"].config(text=f"Peak Upload: {utils.format_speed(stats['max_upload'] * 1024.0)}")
        self.stat_labels["avg_speed"].config(text=f"Avg Speed (D/U): {utils.format_speed(stats['avg_download'] * 1024.0)} / {utils.format_speed(stats['avg_upload'] * 1024.0)}")
        self.stat_labels["total_recv"].config(text=f"Total Received: {stats['total_data_recv_mb']:.1f} MB")
        self.stat_labels["total_sent"].config(text=f"Total Sent: {stats['total_data_sent_mb']:.1f} MB")
        self.stat_labels["peak_time"].config(text=f"Peak Usage Hour: {stats['peak_usage_time']}")
        
        # Load table history database
        self.history_tree.delete(*self.history_tree.get_children())
        rows = database.get_history(limit=100)
        
        for row in rows:
            self.history_tree.insert(
                "", 
                "end", 
                values=(
                    row["timestamp"],
                    utils.format_speed(row["download_speed"] * 1024.0),
                    utils.format_speed(row["upload_speed"] * 1024.0),
                    row["active_connections"],
                    row["status"]
                )
            )

    def confirm_clear_history(self):
        """Asks user to confirm deleting database history."""
        ans = messagebox.askyesno("Warning", "Are you sure you want to permanently delete all network history and logged alerts?")
        if ans:
            database.clear_history()
            self.refresh_history_tab()
            messagebox.showinfo("Cleared", "Database records cleared.")

    def export_report_csv(self):
        """Exports monitoring stats, history, and alerts to a clean CSV report."""
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            title="Export CSV Report"
        )
        if not filename:
            return
            
        try:
            stats = database.get_statistics()
            history = database.get_history(limit=500)
            alerts = database.get_alerts(limit=100)
            
            with open(filename, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # 1. Title section
                writer.writerow(["MINI NETWORK MONITOR - TRAFFIC REPORT"])
                writer.writerow(["Generated on", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
                writer.writerow([])
                
                # 2. Stats section
                writer.writerow(["TRAFFIC STATISTICS OVERVIEW"])
                writer.writerow(["Peak Download Speed", f"{stats['max_download']:.1f} KB/s"])
                writer.writerow(["Peak Upload Speed", f"{stats['max_upload']:.1f} KB/s"])
                writer.writerow(["Average Download Speed", f"{stats['avg_download']:.1f} KB/s"])
                writer.writerow(["Average Upload Speed", f"{stats['avg_upload']:.1f} KB/s"])
                writer.writerow(["Estimated Total Data Sent", f"{stats['total_data_sent_mb']:.2f} MB"])
                writer.writerow(["Estimated Total Data Received", f"{stats['total_data_recv_mb']:.2f} MB"])
                writer.writerow(["Peak Usage Hour Today", stats['peak_usage_time']])
                writer.writerow([])
                
                # 3. History section
                writer.writerow(["MONITORING DATA LOGS (Last 500 records)"])
                writer.writerow(["Timestamp", "Download Speed (KB/s)", "Upload Speed (KB/s)", "Active Connections", "Status"])
                for row in history:
                    writer.writerow([
                        row["timestamp"],
                        f"{row['download_speed']:.2f}",
                        f"{row['upload_speed']:.2f}",
                        row["active_connections"],
                        row["status"]
                    ])
                writer.writerow([])
                
                # 4. Alerts section
                writer.writerow(["RECENT ALERTS AND WARNINGS (Last 100 records)"])
                writer.writerow(["Timestamp", "Alert Type", "Message Details", "Severity"])
                for row in alerts:
                    writer.writerow([
                        row["timestamp"],
                        row["type"],
                        row["message"],
                        row["severity"]
                    ])
                    
            messagebox.showinfo("Success", f"CSV Report exported to: {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export CSV: {e}")

    def export_report_pdf(self):
        """Generates a professional PDF report containing system data using reportlab."""
        filename = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")],
            title="Export PDF Report"
        )
        if not filename:
            return
            
        stats = database.get_statistics()
        history = database.get_history(limit=50)
        alerts = database.get_alerts(limit=50)
        
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            
            doc = SimpleDocTemplate(filename, pagesize=letter)
            story = []
            styles = getSampleStyleSheet()
            
            title_style = ParagraphStyle(
                'TitleStyle',
                parent=styles['Heading1'],
                fontSize=20,
                textColor=colors.HexColor('#11111B'),
                spaceAfter=15
            )
            
            h2_style = ParagraphStyle(
                'H2Style',
                parent=styles['Heading2'],
                fontSize=14,
                textColor=colors.HexColor('#252538'),
                spaceBefore=12,
                spaceAfter=8
            )
            
            body_style = ParagraphStyle(
                'BodyStyle',
                parent=styles['Normal'],
                fontSize=9,
                textColor=colors.HexColor('#3F3F46')
            )
            
            story.append(Paragraph("Mini Network Monitor - Summary Report", title_style))
            story.append(Paragraph(f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", body_style))
            story.append(Spacer(1, 15))
            
            # Stats Table
            story.append(Paragraph("Traffic Statistics", h2_style))
            stats_data = [
                ["Metric Attribute", "Calculated Value"],
                ["Peak Download Speed", f"{stats['max_download']:.1f} KB/s"],
                ["Peak Upload Speed", f"{stats['max_upload']:.1f} KB/s"],
                ["Average Download Speed", f"{stats['avg_download']:.1f} KB/s"],
                ["Average Upload Speed", f"{stats['avg_upload']:.1f} KB/s"],
                ["Total Session Data Received", f"{stats['total_data_recv_mb']:.1f} MB"],
                ["Total Session Data Sent", f"{stats['total_data_sent_mb']:.1f} MB"],
                ["Peak Traffic Hour Today", f"{stats['peak_usage_time']}"]
            ]
            
            t_stats = Table(stats_data, colWidths=[200, 200])
            t_stats.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#252538')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('BOTTOMPADDING', (0,0), (-1,0), 6),
                ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#E5E5EA')),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8F9FA')]),
                ('FONTSIZE', (0,0), (-1,-1), 9),
            ]))
            story.append(t_stats)
            story.append(Spacer(1, 15))
            
            # Alerts Table
            story.append(Paragraph("Logged Alerts (Last 15)", h2_style))
            if not alerts:
                story.append(Paragraph("No alerts detected during monitoring sessions.", body_style))
            else:
                alert_data = [["Timestamp", "Alert Type", "Details", "Severity"]]
                for row in alerts[:15]:
                    alert_data.append([
                        row["timestamp"],
                        row["type"],
                        row["message"],
                        row["severity"]
                    ])
                t_alerts = Table(alert_data, colWidths=[100, 100, 220, 60])
                t_alerts.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#DC3545')),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#E5E5EA')),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#FFF5F5')]),
                    ('FONTSIZE', (0,0), (-1,-1), 8),
                ]))
                story.append(t_alerts)
                
            doc.build(story)
            messagebox.showinfo("Success", f"PDF Report exported to: {filename}")
        except Exception as e:
            logger.error(f"Failed to generate reportlab PDF: {e}")
            messagebox.showerror("Error", f"Failed to export PDF: {e}\nEnsure reportlab is installed.")

    # ==========================================
    # --- ACTIVE DATA UPDATER TICK FUNCTIONS ---
    # ==========================================

    def refresh_interfaces_tab(self):
        """Redraws the details of network adapter cards inside Interfaces view."""
        # Clear old items
        for child in self.if_scroll_frame.winfo_children():
            child.destroy()
            
        adapters = network.get_interfaces_info()
        
        for idx, adapter in enumerate(adapters):
            card = tk.Frame(self.if_scroll_frame, bg=self.colors["card_bg"], bd=1, relief="solid", highlightthickness=0)
            card.config(highlightbackground=self.colors["card_border"])
            card.pack(fill="x", padx=10, pady=6)
            
            # Left vertical accent line
            accent_color = self.colors["success"] if adapter["status"] == "Connected" else self.colors["subtext"]
            bar = tk.Frame(card, width=4, bg=accent_color)
            bar.pack(side="left", fill="y")
            
            # Adapter text fields
            info_frame = tk.Frame(card, bg=self.colors["card_bg"])
            info_frame.pack(side="left", fill="both", expand=True, padx=15, pady=10)
            
            name_lbl = tk.Label(
                info_frame, 
                text=f"{adapter['name']} ({adapter['status']})", 
                font=("Segoe UI", 10, "bold"), 
                bg=self.colors["card_bg"], 
                fg=self.colors["text"]
            )
            name_lbl.pack(anchor="w")
            
            meta_lbl = tk.Label(
                info_frame,
                text=f"IP: {adapter['ipv4']}   |   Netmask: {adapter['netmask']}   |   Broadcast: {adapter['broadcast']}   |   MAC: {adapter['mac']}",
                font=("Segoe UI", 8),
                bg=self.colors["card_bg"],
                fg=self.colors["subtext"]
            )
            meta_lbl.pack(anchor="w", pady=(4, 0))

    def refresh_connections_list(self):
        """Force updates the list of socket connections in table view."""
        self.active_conns = network.get_active_connections()
        self.filter_connections_table()

    def filter_connections_table(self):
        """Filters the socket connections treeview table by user queries."""
        search = self.conn_search_var.get().lower().strip()
        self.conn_tree.delete(*self.conn_tree.get_children())
        
        tcp_c = 0
        udp_c = 0
        
        for conn in getattr(self, "active_conns", []):
            is_tcp = conn["protocol"] == "TCP"
            if is_tcp:
                tcp_c += 1
            else:
                udp_c += 1
                
            # Filter matches
            if (not search or
                search in str(conn["pid"]) or
                search in conn["process"].lower() or
                search in conn["local_addr"].lower() or
                search in conn["remote_addr"].lower() or
                search in conn["protocol"].lower() or
                search in conn["status"].lower()):
                
                self.conn_tree.insert(
                    "", 
                    "end", 
                    values=(
                        conn["pid"],
                        conn["process"],
                        conn["local_addr"],
                        conn["remote_addr"],
                        conn["protocol"],
                        conn["status"] or "N/A"
                    )
                )
                
        self.conn_footer_lbl.config(
            text=f"Total Connections: {len(self.conn_tree.get_children())}   |   TCP: {tcp_c}   |   UDP: {udp_c}"
        )

    def schedule_diagnostics_update(self):
        """Updates latency stats in a slow thread tick (every 8 seconds)."""
        if not self.root.winfo_exists():
            return
            
        def job():
            self.monitor.update_ping_latency()
            
        threading.Thread(target=job, daemon=True).start()
        # Reschedule every 8 seconds
        self.root.after(8000, self.schedule_diagnostics_update)

    def queue_alert_notification(self, alert_type, message, severity):
        """Appends alert triggered in background threads to thread-safe queue."""
        with self.alert_lock:
            self.alert_queue.append((alert_type, message, severity))

    def process_queued_alerts(self):
        """Displays notifications queued by background monitoring alerts thread."""
        with self.alert_lock:
            alerts = list(self.alert_queue)
            self.alert_queue.clear()
            
        for a_type, msg, sev in alerts:
            # Display popup alert to user
            title = f"⚠️ Network Alert [{sev}]"
            messagebox.showwarning(title, f"{a_type}\n\n{msg}")

    def periodic_ui_update(self):
        """The main UI polling loop. Resolves variables from monitor and re-renders screens."""
        if not self.root.winfo_exists():
            return
            
        try:
            # Poll alert warnings
            self.process_queued_alerts()
            
            # Fetch latest data counters
            metrics = self.monitor.get_current_metrics()
            
            # 1. Update Uptime status
            uptime_sec = time.time() - psutil.boot_time()
            self.sidebar_uptime_lbl.config(text=f"Uptime: {utils.format_uptime(uptime_sec)}")
            
            # 2. Update Top indicators bar
            is_conn = metrics["is_connected"]
            if is_conn:
                self.status_bar_internet_lbl.config(text="● Internet: Connected", fg=self.colors["success"])
            else:
                self.status_bar_internet_lbl.config(text="● Internet: Offline", fg=self.colors["danger"])
                
            self.lbl_pub_ip.config(text=f"🌐 Public IP: {metrics['public_ip']}")
            
            # 3. Update Dashboard Page cards
            if self.current_tab == "Dashboard":
                self.cards["download"].config(text=utils.format_speed(metrics["upload_speed"] * 1024.0)) # Note speed delta
                self.cards["upload"].config(text=utils.format_speed(metrics["download_speed"] * 1024.0))
                
                # Fetch actual speed values
                self.cards["download"].config(text=utils.format_speed(metrics["download_speed"] * 1024.0))
                self.cards["upload"].config(text=utils.format_speed(metrics["upload_speed"] * 1024.0))
                
                self.cards["connections"].config(text=str(metrics["connections"]))
                
                ping_l = metrics["ping_latency"]
                if ping_l >= 0:
                    self.cards["ping"].config(text=f"{ping_l:.1f} ms")
                else:
                    self.cards["ping"].config(text="Request timeout")
                    
                # Redraw Matplotlib live speed graph
                self.live_chart.update_chart(self.monitor.upload_history, self.monitor.download_history)

            # 4. Updates for Packet Sniffer page
            elif self.current_tab == "PacketSniffer":
                if network.SCAPY_AVAILABLE:
                    sn_stats = self.monitor.packet_sniffer.get_stats()
                    self.proto_labels["total"].config(text=str(sn_stats["total"]))
                    self.proto_labels["tcp"].config(text=str(sn_stats["tcp"]))
                    self.proto_labels["udp"].config(text=str(sn_stats["udp"]))
                    self.proto_labels["icmp"].config(text=str(sn_stats["icmp"]))
                    self.proto_labels["dns"].config(text=str(sn_stats["dns"]))
                    self.proto_labels["other"].config(text=str(sn_stats["other"]))
                    
                    # Update process bandwidth list table
                    self.bw_tree.delete(*self.bw_tree.get_children())
                    bw_data = self.monitor.packet_sniffer.get_process_bandwidth_data()
                    for item in bw_data[:10]: # Top 10 processes
                        self.bw_tree.insert(
                            "", 
                            "end", 
                            values=(
                                item["process"],
                                utils.format_bytes(item["sent"]),
                                utils.format_bytes(item["recv"]),
                                utils.format_bytes(item["total"])
                            )
                        )
                        
                    # Update suspicious events warnings log
                    self.susp_tree.delete(*self.susp_tree.get_children())
                    susp_events = self.monitor.packet_sniffer.get_suspicious_events()
                    for ev in susp_events[-5:]: # Show last 5 logs
                        self.susp_tree.insert(
                            "", 
                            "end", 
                            values=(
                                ev["timestamp"],
                                ev["process"],
                                ev["port"],
                                ev["direction"],
                                ev["description"]
                            )
                        )
                else:
                    self.sniffer_status_lbl.config(
                        text="Sniffer status: Offline (Install scapy to enable sniffing packet rates per application)",
                        fg=self.colors["danger"]
                    )
            
            # 5. Slow tick calculations for connections lists (every 2 seconds if on connections tab)
            if self.current_tab == "Connections":
                # Automatically refresh list every 2 ticks
                if not hasattr(self, "conn_tick_count"):
                    self.conn_tick_count = 0
                self.conn_tick_count += 1
                if self.conn_tick_count >= 2:
                    self.conn_tick_count = 0
                    self.refresh_connections_list()
                    
        except Exception as e:
            logger.error(f"Error in periodic UI update: {e}")
            
        # Re-schedule update tick
        self.root.after(1000, self.periodic_ui_update)

    # ==========================================
    # --- TRAY MINIMIZATION AND SHUTDOWN ---
    # ==========================================

    def on_window_close(self):
        """Triggered on close: minimizes application to Windows System Tray."""
        if TRAY_AVAILABLE:
            self.minimize_to_tray()
        else:
            self.exit_app()

    def minimize_to_tray(self):
        """Hides the UI window and initializes/shows system tray icon."""
        self.root.withdraw()
        self.is_minimized_to_tray = True
        
        # Start tray loop thread if not already running
        if not self.tray_icon:
            def tray_runner():
                try:
                    img = Image.open(self.icon_path)
                    menu = pystray.Menu(
                        pystray.MenuItem("Show Network Monitor", self.restore_from_tray, default=True),
                        pystray.MenuItem("Exit Application", self.exit_from_tray)
                    )
                    self.tray_icon = pystray.Icon("MiniNetMonitor", img, "Mini Network Monitor", menu)
                    self.tray_icon.run()
                except Exception as e:
                    logger.error(f"Error launching System Tray Icon: {e}")
                    # Re-show application on failure
                    self.root.after(0, self.restore_from_tray)
                    
            threading.Thread(target=tray_runner, daemon=True).start()
            
        logger.info("Application minimized to system tray.")

    def restore_from_tray(self, icon=None, item=None):
        """Restores window from minimized system tray status."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.is_minimized_to_tray = False
        logger.info("Application restored from system tray.")

    def exit_from_tray(self, icon, item):
        """Shutdown helper initiated by system tray menu exit command."""
        self.exit_app()

    def exit_app(self):
        """Kills monitor threads, tray icon context, and exits program gracefully."""
        logger.info("Program Exit: Shutting down Mini Network Monitor.")
        
        # Stop background loops
        self.monitor.stop()
        
        # Stop tray icon
        if self.tray_icon:
            self.tray_icon.stop()
            
        # Destroy widgets and terminate Tkinter interpreter loop
        self.root.quit()
        try:
            self.root.destroy()
        except Exception:
            pass
        sys.exit(0)

if __name__ == "__main__":
    root = tk.Tk()
    
    # Load Theme color from database before initiating UI
    theme = database.get_setting("theme", "Dark")
    
    # Style standard native controls for dark mode
    if theme == "Dark":
        root.config(bg="#1E1E2E")
        
    app = MiniNetworkMonitorApp(root)
    root.mainloop()
