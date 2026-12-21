import tkinter as tk
from typing import List, Tuple, Optional

class MultiMonitorSupport:
    """
    Handles multi-monitor setup detection and coordinate transformations.
    """
    def __init__(self):
        self._root = tk.Tk()
        self._root.withdraw()

    def get_monitors(self) -> List[Tuple[int, int, int, int]]:
        """
        Returns a list of monitor geometries (x, y, width, height).
        """
        # In a real environment, we would use a library like screeninfo
        # Here we simulate using tkinter basics since it's standard
        try:
            # Basic simulation: most systems have at least one primary display
            width = self._root.winfo_screenwidth()
            height = self._root.winfo_screenheight()
            return [(0, 0, width, height)]
        except Exception:
            return []

    def get_virtual_screen_size(self) -> Tuple[int, int]:
        """
        Calculates total virtual desktop area.
        """
        monitors = self.get_monitors()
        if not monitors:
            return (0, 0)
        
        max_x = max(m[0] + m[2] for m in monitors)
        max_y = max(m[1] + m[3] for m in monitors)
        return (max_x, max_y)

    def is_point_on_any_monitor(self, x: int, y: int) -> bool:
        """
        Checks if specific coordinates fall within any detected monitor boundary.
        """
        for mx, my, mw, mh in self.get_monitors():
            if mx <= x < mx + mw and my <= y < my + mh:
                return True
        return False