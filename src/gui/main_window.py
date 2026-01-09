"""Main GUI window for security camera system."""
import cv2
import logging
from typing import Optional
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStatusBar, QMenuBar, QMenu, QMessageBox
)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap, QPainter
import numpy as np
from pathlib import Path

from src.Camera import CameraCapture, RecordingService

logger = logging.getLogger(__name__)


class BackgroundCentralWidget(QWidget):
    """Central widget that paints blurred background."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logo_image: Optional[np.ndarray] = None
        self.blurred_pixmap: Optional[QPixmap] = None
        self.current_size = None
        self.load_logo()
    
    def load_logo(self):
        """Load logo from settings."""
        from config.settings import Settings
        project_root = Path(__file__).parent.parent.parent
        logo_path = project_root / Settings.get_logo_path()
        
        if logo_path.exists():
            try:
                img = cv2.imread(str(logo_path))
                if img is not None:
                    self.logo_image = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    logger.info(f"Loaded logo from {logo_path}")
            except Exception as e:
                logger.warning(f"Error loading logo from {logo_path}: {e}")
        else:
            logger.warning(f"Logo file not found at {logo_path}")
    
    def create_blurred_pixmap(self, size):
        """Create a blurred version of the logo scaled to fill the entire widget."""
        if self.logo_image is None:
            return None
        
        width = size.width()
        height = size.height()
        
        if width <= 0 or height <= 0:
            return None
        
        # Scale logo to fill the entire widget (may crop to maintain aspect ratio)
        logo_h, logo_w = self.logo_image.shape[:2]
        logo_aspect = logo_w / logo_h
        widget_aspect = width / height
        
        # Scale to fill: use the larger dimension to ensure full coverage
        if logo_aspect > widget_aspect:
            # Logo is wider relative to widget, scale to fit height and crop width
            new_h = height
            new_w = int(height * logo_aspect)
        else:
            # Logo is taller relative to widget, scale to fit width and crop height
            new_w = width
            new_h = int(width / logo_aspect)
        
        scaled = cv2.resize(self.logo_image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        # Crop to fill the canvas exactly (center crop)
        y_start = (new_h - height) // 2
        x_start = (new_w - width) // 2
        cropped = scaled[y_start:y_start+height, x_start:x_start+width]
        
        # Apply strong Gaussian blur
        blurred = cv2.GaussianBlur(cropped, (51, 51), 0)
        
        # Convert to QPixmap
        height, width, channel = blurred.shape
        bytes_per_line = 3 * width
        q_image = QImage(blurred.data, width, height, bytes_per_line, QImage.Format_RGB888)
        return QPixmap.fromImage(q_image)
    
    def paintEvent(self, event):
        """Paint the blurred background."""
        if self.logo_image is None:
            super().paintEvent(event)
            return
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Create or update blurred pixmap if size changed
        current_size = self.size()
        if (self.blurred_pixmap is None or 
            self.current_size != current_size):
            self.blurred_pixmap = self.create_blurred_pixmap(current_size)
            self.current_size = current_size
        
        if self.blurred_pixmap:
            # Set opacity for visible but subtle appearance
            painter.setOpacity(0.6)  # Increased from 0.4 to 0.6 for better visibility
            painter.drawPixmap(0, 0, self.blurred_pixmap)
        
        painter.end()
        super().paintEvent(event)  # Paint child widgets on top


class BlurredBackgroundWidget(QWidget):
    """Widget that displays a blurred logo as background."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logo_image: Optional[np.ndarray] = None
        self.blurred_pixmap: Optional[QPixmap] = None
        self.current_size = None
        self.load_logo()
    
    def load_logo(self):
        """Load logo from settings."""
        from config.settings import Settings
        project_root = Path(__file__).parent.parent.parent
        logo_path = project_root / Settings.get_logo_path()
        
        if logo_path.exists():
            try:
                img = cv2.imread(str(logo_path))
                if img is not None:
                    self.logo_image = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    logger.info(f"Loaded logo from {logo_path}")
                else:
                    logger.warning(f"Failed to load logo image from {logo_path}")
            except Exception as e:
                logger.warning(f"Error loading logo from {logo_path}: {e}")
        else:
            logger.warning(f"Logo file not found at {logo_path}")
    
    def create_blurred_pixmap(self, size):
        """Create a blurred version of the logo scaled to fill the entire widget."""
        if self.logo_image is None:
            return None
        
        width = size.width()
        height = size.height()
        
        if width <= 0 or height <= 0:
            return None
        
        # Scale logo to fill the entire widget (may crop to maintain aspect ratio)
        logo_h, logo_w = self.logo_image.shape[:2]
        logo_aspect = logo_w / logo_h
        widget_aspect = width / height
        
        # Scale to fill: use the larger dimension to ensure full coverage
        if logo_aspect > widget_aspect:
            # Logo is wider relative to widget, scale to fit height and crop width
            new_h = height
            new_w = int(height * logo_aspect)
        else:
            # Logo is taller relative to widget, scale to fit width and crop height
            new_w = width
            new_h = int(width / logo_aspect)
        
        scaled = cv2.resize(self.logo_image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        # Crop to fill the canvas exactly (center crop)
        y_start = (new_h - height) // 2
        x_start = (new_w - width) // 2
        cropped = scaled[y_start:y_start+height, x_start:x_start+width]
        
        # Apply strong Gaussian blur
        blurred = cv2.GaussianBlur(cropped, (51, 51), 0)
        
        # Convert to QPixmap
        height, width, channel = blurred.shape
        bytes_per_line = 3 * width
        q_image = QImage(blurred.data, width, height, bytes_per_line, QImage.Format_RGB888)
        return QPixmap.fromImage(q_image)
    
    def paintEvent(self, event):
        """Paint the blurred background."""
        if self.logo_image is None:
            super().paintEvent(event)
            return
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Create or update blurred pixmap if size changed
        current_size = self.size()
        if (self.blurred_pixmap is None or 
            self.current_size != current_size):
            self.blurred_pixmap = self.create_blurred_pixmap(current_size)
            self.current_size = current_size
        
        if self.blurred_pixmap:
            # Set opacity for visible but subtle appearance
            painter.setOpacity(0.6)  # Increased from 0.4 to 0.6 for better visibility
            painter.drawPixmap(0, 0, self.blurred_pixmap)
        
        painter.end()
        super().paintEvent(event)  # Paint child widgets on top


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
        
        # Rotation state (0 = normal, 90 = clockwise, 180 = upside down, 270 = counter-clockwise)
        from config.settings import Settings
        self.rotation: int = Settings.get_display_rotation()
    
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
                    # Apply rotation transformation
                    rotated_frame = self.apply_rotation(frame)
                    
                    # Store frame dimensions for recording (after rotation)
                    if self.frame_width is None or self.frame_height is None:
                        self.frame_height, self.frame_width = rotated_frame.shape[:2]
                    
                    self.frame_ready.emit(rotated_frame)
                    
                    # Write to recording if active
                    if self.recording_service and self.recording_service.get_recording_status():
                        self.recording_service.write_frame(rotated_frame)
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
        self.running = False
        if self.recording_service:
            self.recording_service.stop_recording()
        self.wait()
    
    def start_recording(self) -> bool:
        if self.frame_width is None or self.frame_height is None:
            return False
        if not self.recording_service:
            self.recording_service = RecordingService()
        return self.recording_service.start_recording(self.frame_width, self.frame_height)
    
    def stop_recording(self) -> Optional[str]:
        if self.recording_service:
            return self.recording_service.stop_recording()
        return None
    
    def is_recording(self) -> bool:
        return self.recording_service and self.recording_service.get_recording_status()
    
    def set_rotation(self, rotation: int):
        """Set rotation for camera frames."""
        old_rotation = self.rotation
        self.rotation = rotation
        
        # Update frame dimensions if they were already set and rotation involves 90°/270°
        if self.frame_width is not None and self.frame_height is not None:
            # If switching between 0°/180° and 90°/270° (or vice versa), swap dimensions
            if (old_rotation in [0, 180] and rotation in [90, 270]) or \
               (old_rotation in [90, 270] and rotation in [0, 180]):
                self.frame_width, self.frame_height = self.frame_height, self.frame_width
    
    def apply_rotation(self, frame: np.ndarray) -> np.ndarray:
        """
        Apply rotation transformation to frame.
        
        Args:
            frame: Input frame as numpy array
            
        Returns:
            Rotated frame
        """
        if self.rotation == 0:
            return frame
        elif self.rotation == 90:
            return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif self.rotation == 180:
            return cv2.rotate(frame, cv2.ROTATE_180)
        elif self.rotation == 270:
            return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        else:
            logger.warning(f"Invalid rotation value: {self.rotation}, using 0°")
            return frame


class MainWindow(QMainWindow):
    
    def __init__(self):
        super().__init__()
        self.camera_thread: Optional[CameraThread] = None
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_frame_display)
        
        # Rotation state (0 = normal, 90 = clockwise, 180 = upside down, 270 = counter-clockwise)
        from config.settings import Settings
        self.display_rotation: int = Settings.get_display_rotation()
        
        self.init_ui()
        self.setup_logging()
    
    def init_ui(self):
        self.setWindowTitle("Security Camera System")
        self.setMinimumSize(800, 600)
        
        # Set window icon
        from src.utils.icons import load_app_icon
        app_icon = load_app_icon()
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)
        
        # Central widget with background - use custom widget that paints background
        central_widget = BackgroundCentralWidget(self)
        self.setCentralWidget(central_widget)
        
        # Main content widget (semi-transparent background for readability)
        content_widget = QWidget(central_widget)
        content_widget.setStyleSheet("background-color: rgba(30, 30, 30, 0.5);")  # More transparent to show background better
        content_widget.setAttribute(Qt.WA_OpaquePaintEvent, False)  # Allow transparency
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 10, 10, 10)
        content_widget.setLayout(main_layout)
        
        # Layout for central widget to manage content
        central_layout = QVBoxLayout()
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.addWidget(content_widget)
        central_widget.setLayout(central_layout)
        
        # Video display area
        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background-color: rgba(0, 0, 0, 0.5); color: white; border: 2px solid rgba(255, 255, 255, 0.3); border-radius: 8px;")
        self.video_label.setText("Camera not connected")
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setAttribute(Qt.WA_OpaquePaintEvent, False)  # Allow transparency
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
        self.status_label.setStyleSheet("padding: 5px; color: #ffffff; background-color: rgba(45, 45, 45, 0.8); border-radius: 4px;")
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
        menubar = self.menuBar()
        
        # Settings menu
        settings_menu = menubar.addMenu("Settings")
        settings_menu.addAction("Camera Settings...")  # Placeholder for future
        
        # Rotation submenu
        rotation_menu = settings_menu.addMenu("Display Rotation")
        rotation_menu.addAction("Normal (0°)", lambda: self.set_rotation(0))
        rotation_menu.addAction("Rotate 90° Clockwise", lambda: self.set_rotation(90))
        rotation_menu.addAction("Rotate 180°", lambda: self.set_rotation(180))
        rotation_menu.addAction("Rotate 90° Counter-clockwise", lambda: self.set_rotation(270))


    
    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    def toggle_camera(self):
        if self.camera_thread and self.camera_thread.isRunning():
            # Disconnect
            self.disconnect_camera()
        else:
            # Connect
            self.connect_camera()
    
    def connect_camera(self):
        if self.camera_thread and self.camera_thread.isRunning():
            return
        
        self.connect_btn.setEnabled(False)
        self.connect_btn.setText("Connecting...")
        self.statusBar().showMessage("Connecting to camera...")
        
        from config.settings import Settings
        self.camera_thread = CameraThread(Settings.get_rtsp_url())
        self.camera_thread.set_rotation(self.display_rotation)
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
    
    def set_rotation(self, rotation: int):
        """Set display rotation and update camera thread if connected."""
        self.display_rotation = rotation
        if self.camera_thread and self.camera_thread.isRunning():
            # If recording is active, stop it (dimensions may change)
            was_recording = self.camera_thread.is_recording()
            if was_recording:
                filename = self.camera_thread.stop_recording()
                self.record_btn.setText("Start Recording")
                self.recording_indicator.setVisible(False)
            
            # Update rotation in camera thread
            self.camera_thread.set_rotation(rotation)
            
            # Restart recording if it was active (will use new dimensions from next frame)
            if was_recording:
                # Wait a moment for dimensions to update, then restart
                # Note: This will restart on next frame when dimensions are known
                QTimer.singleShot(100, lambda: self._restart_recording_after_rotation(filename))
            else:
                self.statusBar().showMessage(f"Rotation set to {rotation}°")
        else:
            self.statusBar().showMessage(f"Rotation set to {rotation}° (will apply on next connection)")
    
    def _restart_recording_after_rotation(self, previous_filename: Optional[str]):
        """Restart recording after rotation change."""
        if self.camera_thread and self.camera_thread.isRunning():
            if self.camera_thread.start_recording():
                self.record_btn.setText("Stop Recording")
                self.recording_indicator.setVisible(True)
                msg = f"Rotation changed. Recording restarted."
                if previous_filename:
                    msg += f" Previous: {previous_filename}"
                self.statusBar().showMessage(msg)
            else:
                self.statusBar().showMessage("Rotation changed. Please restart recording manually.")
    
    
    def closeEvent(self, event):
        """Handle window close event."""
        if self.camera_thread and self.camera_thread.isRunning():
            self.disconnect_camera()
        event.accept()

