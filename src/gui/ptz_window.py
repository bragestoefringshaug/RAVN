"""PTZ Control Window for camera pan-tilt-zoom operations."""
import logging
from typing import Optional
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QGridLayout, QDialog
)
from PyQt5.QtCore import Qt

from src.ptz import PTZController

logger = logging.getLogger(__name__)


class PTZWindow(QDialog):
    """Separate window for PTZ controls."""
    
    def __init__(self, ptz_controller: Optional[PTZController] = None, parent=None, rotation: int = 0):
        super().__init__(parent)
        self.ptz_controller = ptz_controller
        self.rotation = rotation
        self.setWindowTitle("PTZ Controls")
        self.setMinimumSize(200, 250)
        self.setMaximumSize(250, 300)
        self.setWindowFlags(Qt.Window | Qt.WindowCloseButtonHint | Qt.WindowMinimizeButtonHint)
        
        self.init_ui()
        self.apply_dark_theme()
    
    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(10)
        
        title = QLabel("PTZ Controls")
        title.setStyleSheet("font-weight: bold; font-size: 14px; color: #ffffff; padding: 5px;")
        title.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title)
        
        ptz_grid = QGridLayout()
        ptz_grid.setSpacing(8)
        
        button_size = 60
        
        self.ptz_up_btn = QPushButton("↑")
        self.ptz_up_btn.setFixedSize(button_size, button_size)
        self.ptz_up_btn.setEnabled(False)
        self.ptz_up_btn.released.connect(self.ptz_stop)
        
        self.ptz_left_btn = QPushButton("←")
        self.ptz_left_btn.setFixedSize(button_size, button_size)
        self.ptz_left_btn.setEnabled(False)
        self.ptz_left_btn.released.connect(self.ptz_stop)
        
        self.ptz_right_btn = QPushButton("→")
        self.ptz_right_btn.setFixedSize(button_size, button_size)
        self.ptz_right_btn.setEnabled(False)
        self.ptz_right_btn.released.connect(self.ptz_stop)
        
        self.ptz_down_btn = QPushButton("↓")
        self.ptz_down_btn.setFixedSize(button_size, button_size)
        self.ptz_down_btn.setEnabled(False)
        self.ptz_down_btn.released.connect(self.ptz_stop)
        
        self._remap_buttons()
        
        ptz_grid.addWidget(self.ptz_up_btn, 0, 1)
        ptz_grid.addWidget(self.ptz_left_btn, 1, 0)
        ptz_grid.addWidget(self.ptz_right_btn, 1, 2)
        ptz_grid.addWidget(self.ptz_down_btn, 2, 1)
        
        grid_widget = QWidget()
        grid_widget.setLayout(ptz_grid)
        main_layout.addWidget(grid_widget, alignment=Qt.AlignCenter)
        
        self.status_label = QLabel("PTZ: Disconnected")
        self.status_label.setStyleSheet("padding: 5px; color: #888888; font-size: 10px;")
        self.status_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.status_label)
        
        main_layout.addStretch()
        self.setLayout(main_layout)
    
    def apply_dark_theme(self):
        dark_stylesheet = """
        QDialog {
            background-color: #1e1e1e;
            color: #ffffff;
        }
        
        QPushButton {
            background-color: #2d2d2d;
            color: #ffffff;
            border: 1px solid #3d3d3d;
            border-radius: 4px;
            font-size: 18px;
            font-weight: bold;
        }
        
        QPushButton:hover {
            background-color: #3d3d3d;
            border: 1px solid #4d4d4d;
        }
        
        QPushButton:pressed {
            background-color: #252525;
            border: 1px solid #2d2d2d;
        }
        
        QPushButton:disabled {
            background-color: #1a1a1a;
            color: #666666;
            border: 1px solid #2d2d2d;
        }
        """
        self.setStyleSheet(dark_stylesheet)
    
    def set_ptz_controller(self, ptz_controller: Optional[PTZController]):
        self.ptz_controller = ptz_controller
        if ptz_controller and ptz_controller.is_connected:
            self.enable_ptz_controls()
            self.status_label.setText("PTZ: Connected")
            self.status_label.setStyleSheet("padding: 5px; color: #4caf50; font-size: 10px;")
        else:
            self.disable_ptz_controls()
            self.status_label.setText("PTZ: Disconnected")
            self.status_label.setStyleSheet("padding: 5px; color: #888888; font-size: 10px;")
    
    def enable_ptz_controls(self):
        self.ptz_up_btn.setEnabled(True)
        self.ptz_down_btn.setEnabled(True)
        self.ptz_left_btn.setEnabled(True)
        self.ptz_right_btn.setEnabled(True)
    
    def disable_ptz_controls(self):
        self.ptz_up_btn.setEnabled(False)
        self.ptz_down_btn.setEnabled(False)
        self.ptz_left_btn.setEnabled(False)
        self.ptz_right_btn.setEnabled(False)
    
    def set_rotation(self, rotation: int):
        self.rotation = rotation
        self._remap_buttons()
    
    def _remap_buttons(self):
        for btn in [self.ptz_up_btn, self.ptz_down_btn, self.ptz_left_btn, self.ptz_right_btn]:
            try:
                btn.pressed.disconnect()
            except TypeError:
                pass
        
        rotation_map = {
            0: (self._tilt_up, self._tilt_down, self._pan_left, self._pan_right),
            90: (self._pan_right, self._pan_left, self._tilt_up, self._tilt_down),
            180: (self._tilt_down, self._tilt_up, self._pan_right, self._pan_left),
            270: (self._pan_left, self._pan_right, self._tilt_down, self._tilt_up)
        }
        
        up, down, left, right = rotation_map.get(self.rotation, rotation_map[0])
        if self.rotation not in rotation_map:
            logger.warning(f"Invalid rotation value: {self.rotation}, using 0°")
        
        self.ptz_up_btn.pressed.connect(up)
        self.ptz_down_btn.pressed.connect(down)
        self.ptz_left_btn.pressed.connect(left)
        self.ptz_right_btn.pressed.connect(right)
    
    def _pan_left(self):
        if self.ptz_controller:
            self.ptz_controller.pan_left()
    
    def _pan_right(self):
        if self.ptz_controller:
            self.ptz_controller.pan_right()
    
    def _tilt_up(self):
        if self.ptz_controller:
            self.ptz_controller.tilt_up()
    
    def _tilt_down(self):
        if self.ptz_controller:
            self.ptz_controller.tilt_down()
    
    def ptz_stop(self):
        if self.ptz_controller:
            self.ptz_controller.stop()
