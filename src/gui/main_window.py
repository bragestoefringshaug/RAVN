"""Main GUI window for security camera system."""
import cv2
import logging
from typing import Optional
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStatusBar, QMenuBar, QMenu, QMessageBox
)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap
import numpy as np

from src.Camera import CameraCapture, RecordingService

logger = logging.getLogger(__name__)


class CameraThread(QThread):
    """Thread for camera capture to prevent GUI freezing."""
    
    frame_ready = pyqtSignal(np.ndarray)  # Signal emitted when new frame is ready
    connection_status_changed = pyqtSignal(bool)  # Signal for connection status
    error_occurred = pyqtSignal(str)  # Signal for errors
    
    def __init__(self, rtsp_url: Optional[str] = None):
        super().__init__()
        self.rtsp_url = rtsp_url
        self.camera: Optional[CameraCapture] = None
        self.running = False
        self.recording_service: Optional[RecordingService] = None
        self.frame_width: Optional[int] = None
        self.frame_height: Optional[int] = None
    
    def run(self):
        """Main thread loop for camera capture."""
        try:
            self.camera = CameraCapture(self.rtsp_url)
            if not self.camera.start():
                self.error_occurred.emit("Failed to connect to camera")
                self.connection_status_changed.emit(False)
                return
            
            self.connection_status_changed.emit(True)
            self.running = True
            
            while self.running:
                ret, frame = self.camera.read_frame()
                if ret and frame is not None:
                    # Store frame dimensions for recording
                    if self.frame_width is None or self.frame_height is None:
                        self.frame_height, self.frame_width = frame.shape[:2]
                    
                    self.frame_ready.emit(frame)
                    
                    # Write to recording if active
                    if self.recording_service and self.recording_service.get_recording_status():
                        self.recording_service.write_frame(frame)
                else:
                    # Connection lost
                    self.connection_status_changed.emit(False)
                    self.running = False
                    break
                    
                self.msleep(33)  # ~30 FPS
                
        except Exception as e:
            logger.error(f"Camera thread error: {e}")
            self.error_occurred.emit(str(e))
            self.connection_status_changed.emit(False)
        finally:
            if self.camera:
                self.camera.stop()
    
    def stop(self):
        """Stop the camera thread."""
        self.running = False
        if self.recording_service:
            self.recording_service.stop_recording()
        self.wait()
    
    def start_recording(self) -> bool:
        """Start recording using current frame dimensions."""
        if self.frame_width is None or self.frame_height is None:
            return False
        if not self.recording_service:
            self.recording_service = RecordingService()
        return self.recording_service.start_recording(self.frame_width, self.frame_height)
    
    def stop_recording(self) -> Optional[str]:
        """Stop recording and return filename."""
        if self.recording_service:
            return self.recording_service.stop_recording()
        return None
    
    def is_recording(self) -> bool:
        """Check if currently recording."""
        return self.recording_service and self.recording_service.get_recording_status()


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        self.camera_thread: Optional[CameraThread] = None
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_frame_display)
        
        self.init_ui()
        self.setup_logging()
    
    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("Security Camera System")
        self.setMinimumSize(800, 600)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)
        
        # Video display area
        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background-color: black; color: white;")
        self.video_label.setText("Camera not connected")
        self.video_label.setMinimumSize(640, 480)
        main_layout.addWidget(self.video_label, stretch=1)
        
        # Control panel
        control_layout = QHBoxLayout()
        
        # Connection controls
        self.connect_btn = QPushButton("Connect Camera")
        self.connect_btn.clicked.connect(self.toggle_camera)
        control_layout.addWidget(self.connect_btn)
        
        # Recording controls
        self.record_btn = QPushButton("Start Recording")
        self.record_btn.clicked.connect(self.toggle_recording)
        self.record_btn.setEnabled(False)
        control_layout.addWidget(self.record_btn)
        
        # Status indicator
        self.status_label = QLabel("Status: Disconnected")
        self.status_label.setStyleSheet("padding: 5px; color: #ffffff;")
        control_layout.addWidget(self.status_label)
        
        # Recording indicator
        self.recording_indicator = QLabel("● REC")
        self.recording_indicator.setStyleSheet(
            "color: red; font-weight: bold; padding: 5px;"
        )
        self.recording_indicator.setVisible(False)
        control_layout.addWidget(self.recording_indicator)
        
        control_layout.addStretch()
        main_layout.addLayout(control_layout)
        
        # Menu bar
        self.create_menu_bar()
        
        # Status bar
        self.statusBar().showMessage("Ready")
        
        # Apply dark theme
        self.apply_dark_theme()
    
    def apply_dark_theme(self):
        """Apply dark theme stylesheet to the application."""
        dark_stylesheet = """
        QMainWindow {
            background-color: #1e1e1e;
            color: #ffffff;
        }
        
        QWidget {
            background-color: #1e1e1e;
            color: #ffffff;
        }
        
        QLabel {
            background-color: #1e1e1e;
            color: #ffffff;
        }
        
        QPushButton {
            background-color: #2d2d2d;
            color: #ffffff;
            border: 1px solid #3d3d3d;
            border-radius: 4px;
            padding: 8px 16px;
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
        
        QMenuBar {
            background-color: #252525;
            color: #ffffff;
            border-bottom: 1px solid #3d3d3d;
        }
        
        QMenuBar::item {
            background-color: transparent;
            padding: 4px 8px;
        }
        
        QMenuBar::item:selected {
            background-color: #3d3d3d;
        }
        
        QMenu {
            background-color: #252525;
            color: #ffffff;
            border: 1px solid #3d3d3d;
        }
        
        QMenu::item:selected {
            background-color: #3d3d3d;
        }
        
        QStatusBar {
            background-color: #252525;
            color: #ffffff;
            border-top: 1px solid #3d3d3d;
        }
        
        QStatusBar::item {
            border: none;
        }
        """
        self.setStyleSheet(dark_stylesheet)
    
    def create_menu_bar(self):
        """Create menu bar with future expansion options."""
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("File")
        exit_action = file_menu.addAction("Exit")
        exit_action.triggered.connect(self.close)
        
        # View menu
        view_menu = menubar.addMenu("View")
        view_menu.addAction("Recordings...")  # Placeholder for future
        
        # Settings menu
        settings_menu = menubar.addMenu("Settings")
        settings_menu.addAction("Camera Settings...")  # Placeholder for future
        
        # Help menu
        help_menu = menubar.addMenu("Help")
        about_action = help_menu.addAction("About")
        about_action.triggered.connect(self.show_about)
    
    def setup_logging(self):
        """Setup basic logging configuration."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    def toggle_camera(self):
        """Toggle camera connection."""
        if self.camera_thread and self.camera_thread.isRunning():
            # Disconnect
            self.disconnect_camera()
        else:
            # Connect
            self.connect_camera()
    
    def connect_camera(self):
        """Connect to camera."""
        if self.camera_thread and self.camera_thread.isRunning():
            return
        
        self.connect_btn.setEnabled(False)
        self.connect_btn.setText("Connecting...")
        self.statusBar().showMessage("Connecting to camera...")
        
        from config.settings import Settings
        self.camera_thread = CameraThread(Settings.get_rtsp_url())
        self.camera_thread.frame_ready.connect(self.on_frame_ready)
        self.camera_thread.connection_status_changed.connect(self.on_connection_status_changed)
        self.camera_thread.error_occurred.connect(self.on_camera_error)
        self.camera_thread.start()
    
    def disconnect_camera(self):
        """Disconnect from camera."""
        if self.camera_thread:
            self.camera_thread.stop()
            self.camera_thread = None
        
        self.connect_btn.setText("Connect Camera")
        self.record_btn.setEnabled(False)
        self.recording_indicator.setVisible(False)
        self.video_label.setText("Camera not connected")
        self.status_label.setText("Status: Disconnected")
        self.statusBar().showMessage("Disconnected")
        self.update_timer.stop()
    
    def on_frame_ready(self, frame: np.ndarray):
        """Handle new frame from camera thread."""
        # Convert frame to QPixmap for display
        height, width, channel = frame.shape
        bytes_per_line = 3 * width
        q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
        pixmap = QPixmap.fromImage(q_image)
        
        # Scale to fit label while maintaining aspect ratio
        scaled_pixmap = pixmap.scaled(
            self.video_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.video_label.setPixmap(scaled_pixmap)
    
    def on_connection_status_changed(self, connected: bool):
        """Handle connection status change."""
        if connected:
            self.connect_btn.setText("Disconnect Camera")
            self.connect_btn.setEnabled(True)
            self.record_btn.setEnabled(True)
            self.status_label.setText("Status: Connected")
            self.status_label.setStyleSheet("color: #4caf50; padding: 5px;")
            self.statusBar().showMessage("Camera connected")
            self.update_timer.start(33)  # ~30 FPS
        else:
            self.connect_btn.setText("Connect Camera")
            self.connect_btn.setEnabled(True)
            self.record_btn.setEnabled(False)
            self.status_label.setText("Status: Disconnected")
            self.status_label.setStyleSheet("padding: 5px; color: #ffffff;")
            self.statusBar().showMessage("Camera disconnected")
            self.update_timer.stop()
    
    def on_camera_error(self, error_msg: str):
        """Handle camera error."""
        self.connect_btn.setText("Connect Camera")
        self.connect_btn.setEnabled(True)
        self.record_btn.setEnabled(False)
        self.status_label.setText("Status: Error")
        self.status_label.setStyleSheet("color: #f44336; padding: 5px;")
        self.statusBar().showMessage(f"Error: {error_msg}")
        QMessageBox.critical(self, "Camera Error", f"Failed to connect to camera:\n{error_msg}")
    
    def toggle_recording(self):
        """Toggle recording."""
        if not self.camera_thread or not self.camera_thread.isRunning():
            return
        
        if self.camera_thread.is_recording():
            # Stop recording
            filename = self.camera_thread.stop_recording()
            self.record_btn.setText("Start Recording")
            self.recording_indicator.setVisible(False)
            if filename:
                self.statusBar().showMessage(f"Recording saved: {filename}")
        else:
            # Start recording
            if self.camera_thread.start_recording():
                self.record_btn.setText("Stop Recording")
                self.recording_indicator.setVisible(True)
                self.statusBar().showMessage("Recording started")
            else:
                QMessageBox.warning(
                    self,
                    "Recording Error",
                    "Failed to start recording. Camera may not be ready. Please wait for connection."
                )
    
    def update_frame_display(self):
        """Update frame display (called by timer)."""
        # Frame updates are handled by on_frame_ready signal
        pass
    
    def show_about(self):
        """Show about dialog."""
        QMessageBox.about(
            self,
            "About Security Camera System",
            "Security Camera System v1.0\n\n"
            "A modular security camera monitoring system with recording capabilities."
        )
    
    def closeEvent(self, event):
        """Handle window close event."""
        if self.camera_thread and self.camera_thread.isRunning():
            self.disconnect_camera()
        event.accept()

