import matplotlib
# Use TkAgg backend specifically for Tkinter canvas embedding
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

class LiveChart:
    """Wrapper to embed an optimized real-time Matplotlib chart in the Tkinter application."""
    def __init__(self, parent_frame):
        # Configure overall Matplotlib parameters for a professional dark look
        plt.style.use('dark_background')
        
        # Create figure and axes
        # Width/height are set in inches. DPI determines resolution.
        self.fig, self.ax = plt.subplots(figsize=(6, 2.5), dpi=100)
        
        # Color palettes matching the modern theme (Catppuccin Mocha-like)
        # Background: #252538 (sidebar/card bg)
        # Grid/Lines: #3A3A54 (active highlight)
        # Upload: #F38BA8 (rose/pink)
        # Download: #A6E3A1 (light green)
        # Text/Labels: #CDD6F4 (off-white)
        self.fig.patch.set_facecolor('#252538')
        self.ax.set_facecolor('#252538')
        
        # Keep fixed X data (60 seconds)
        self.x_data = list(range(-59, 1))
        
        # Initialize lines with zero traffic
        self.upload_line, = self.ax.plot(
            self.x_data, [0.0] * 60, 
            color='#F38BA8', label='Upload (KB/s)', 
            linewidth=2, antialiased=True
        )
        self.download_line, = self.ax.plot(
            self.x_data, [0.0] * 60, 
            color='#A6E3A1', label='Download (KB/s)', 
            linewidth=2, antialiased=True
        )
        
        # Style the graph area
        self.ax.spines['top'].set_visible(False)
        self.ax.spines['right'].set_visible(False)
        self.ax.spines['left'].set_color('#3A3A54')
        self.ax.spines['bottom'].set_color('#3A3A54')
        self.ax.tick_params(colors='#CDD6F4', labelsize=8)
        self.ax.grid(True, color='#3A3A54', linestyle=':', alpha=0.6)
        
        # Set titles and axes
        self.ax.set_ylabel("Speed (KB/s)", color='#CDD6F4', fontsize=9)
        self.ax.set_xlabel("Time (seconds ago)", color='#CDD6F4', fontsize=8)
        self.ax.legend(
            loc='upper left', 
            facecolor='#1E1E2E', 
            edgecolor='#3A3A54', 
            labelcolor='#CDD6F4',
            fontsize=8
        )
        
        # Adjust layout spacing to avoid trimming titles/labels
        self.fig.tight_layout()
        
        # Convert figure to Tkinter widget
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent_frame)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.config(bg='#252538')

    def get_widget(self):
        """Returns the canvas Tkinter widget to pack in the layout."""
        return self.canvas_widget

    def update_chart(self, upload_history: list, download_history: list):
        """Updates the plotted values and rescales Y axis dynamically."""
        try:
            # Set new data values on the line structures directly (fast path)
            self.upload_line.set_ydata(upload_history)
            self.download_line.set_ydata(download_history)
            
            # Rescale the Y-axis limits dynamically based on the highest throughput
            max_val = max(max(upload_history), max(download_history), 50.0) # min scale threshold of 50 KB/s
            self.ax.set_ylim(-2.0, max_val * 1.15)
            
            # Draw call
            self.canvas.draw_idle()
        except Exception:
            # Ignore draw errors during application shutdown
            pass
            
    def close(self):
        """Cleans up the figure object."""
        plt.close(self.fig)
