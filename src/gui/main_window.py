"""Main GUI window for security camera system."""
import cv2
import logging
import os
import platform
import subprocess
from typing import Optional
from pathlib import Path
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStatusBar, QMenuBar, QMenu, QMessageBox, QGridLayout, QDialog
)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap, QPainter
import numpy as np

from src.Camera import CameraCapture, RecordingService
from src.ptz import PTZController
from src.gui.ptz_window import PTZWindow
from src.gui.add_face_dialog import AddFaceDialog
from config.settings import Settings
from src.face_recognition import FaceRecognitionWorker, FaceDatabase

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
        if self.logo_image is None:
            return None
        
        width = size.width()
        height = size.height()
        
        if width <= 0 or height <= 0:
            return None
        
        logo_h, logo_w = self.logo_image.shape[:2]
        logo_aspect = logo_w / logo_h
        widget_aspect = width / height
        
        if logo_aspect > widget_aspect:
            new_h = height
            new_w = int(height * logo_aspect)
        else:
            new_w = width
            new_h = int(width / logo_aspect)
        
        scaled = cv2.resize(self.logo_image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        y_start = (new_h - height) // 2
        x_start = (new_w - width) // 2
        cropped = scaled[y_start:y_start+height, x_start:x_start+width]
        
        blurred = cv2.GaussianBlur(cropped, (51, 51), 0)
        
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
        
        current_size = self.size()
        if (self.blurred_pixmap is None or 
            self.current_size != current_size):
            self.blurred_pixmap = self.create_blurred_pixmap(current_size)
            self.current_size = current_size
        
        if self.blurred_pixmap:
            painter.setOpacity(0.6)
            painter.drawPixmap(0, 0, self.blurred_pixmap)
        
        painter.end()
        super().paintEvent(event)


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
        
        from config.settings import Settings
        self.rotation: int = Settings.get_display_rotation()
    
    def run(self):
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
                    rotated_frame = self.apply_rotation(frame)
                    
                    if self.frame_width is None or self.frame_height is None:
                        self.frame_height, self.frame_width = rotated_frame.shape[:2]
                    
                    self.frame_ready.emit(rotated_frame)
                    
                    if self.recording_service and self.recording_service.get_recording_status():
                        self.recording_service.write_frame(rotated_frame)
                else:
                    self.connection_status_changed.emit(False)
                    self.running = False
                    break
                    
                self.msleep(33)
                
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
        old_rotation = self.rotation
        self.rotation = rotation
        
        if self.frame_width is not None and self.frame_height is not None:
            if (old_rotation in [0, 180] and rotation in [90, 270]) or \
               (old_rotation in [90, 270] and rotation in [0, 180]):
                self.frame_width, self.frame_height = self.frame_height, self.frame_width
    
    def apply_rotation(self, frame: np.ndarray) -> np.ndarray:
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
        
        self.ptz_controller: Optional[PTZController] = None
        self.ptz_window: Optional[PTZWindow] = None
        
        from config.settings import Settings
        self.display_rotation: int = Settings.get_display_rotation()
        
        # Face recognition components
        self.face_database: Optional[FaceDatabase] = None
        self.face_recognition_worker: Optional[FaceRecognitionWorker] = None
        self.face_recognition_enabled: bool = Settings.get_face_recognition_enabled()
        self.current_frame: Optional[np.ndarray] = None
        self.detected_faces: list = []
        
        self.init_ui()
        self.setup_logging()
        self.init_face_recognition()
    
    def init_ui(self):
        self.setWindowTitle("Security Camera System")
        self.setMinimumSize(800, 600)
        
        from src.utils.icons import load_app_icon
        app_icon = load_app_icon()
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)
        
        central_widget = BackgroundCentralWidget(self)
        self.setCentralWidget(central_widget)
        
        content_widget = QWidget(central_widget)
        content_widget.setStyleSheet("background-color: rgba(30, 30, 30, 0.5);")
        content_widget.setAttribute(Qt.WA_OpaquePaintEvent, False)
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 10, 10, 10)
        content_widget.setLayout(main_layout)
        
        central_layout = QVBoxLayout()
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.addWidget(content_widget)
        central_widget.setLayout(central_layout)
        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background-color: rgba(0, 0, 0, 0.5); color: white; border: 2px solid rgba(255, 255, 255, 0.3); border-radius: 8px;")
        self.video_label.setText("Camera not connected")
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setAttribute(Qt.WA_OpaquePaintEvent, False)
        main_layout.addWidget(self.video_label, stretch=1)
        
        control_layout = QHBoxLayout()
        
        self.connect_btn = QPushButton("Connect Camera")
        self.connect_btn.clicked.connect(self.toggle_camera)
        control_layout.addWidget(self.connect_btn)
        
        self.ptz_btn = QPushButton("PTZ Controls")
        self.ptz_btn.clicked.connect(self.toggle_ptz_window)
        control_layout.addWidget(self.ptz_btn)
        
        self.status_label = QLabel("Status: Disconnected")
        self.status_label.setStyleSheet("padding: 5px; color: #ffffff; background-color: rgba(45, 45, 45, 0.8); border-radius: 4px;")
        control_layout.addWidget(self.status_label)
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
        
        # Recording menu
        recording_menu = menubar.addMenu("Recording")
        self.start_recording_action = recording_menu.addAction("Start Recording", self.start_recording)
        self.start_recording_action.setEnabled(False)
        self.stop_recording_action = recording_menu.addAction("Stop Recording", self.stop_recording)
        self.stop_recording_action.setEnabled(False)
        recording_menu.addSeparator()
        recording_menu.addAction("Show Recordings", self.show_recordings_folder)
        
        # Face Recognition menu
        face_recognition_menu = menubar.addMenu("Face Recognition")
        self.enable_face_recognition_action = face_recognition_menu.addAction("Enable Face Recognition", self.enable_face_recognition)
        self.enable_face_recognition_action.setCheckable(True)
        self.enable_face_recognition_action.setEnabled(False)
        face_recognition_menu.addSeparator()
        self.add_face_action = face_recognition_menu.addAction("Add Face to Database", self.show_add_face_dialog)
        self.add_face_action.setEnabled(False)
        
        # Settings menu
        settings_menu = menubar.addMenu("Settings")
        settings_menu.addAction("Camera Settings...")
        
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
    
    def init_face_recognition(self):
        """Initialize face recognition components."""
        try:
            database_path = Settings.get_face_recognition_database_path()
            self.face_database = FaceDatabase(database_path)
            
            if self.face_recognition_enabled:
                self.start_face_recognition_worker()
                self.enable_face_recognition_action.setChecked(True)
            else:
                self.enable_face_recognition_action.setChecked(False)
            
            logger.info("Face recognition initialized")
        except Exception as e:
            logger.error(f"Error initializing face recognition: {e}")
            self.face_recognition_enabled = False
    
    def start_face_recognition_worker(self):
        """Start the face recognition worker thread."""
        if self.face_recognition_worker is not None and self.face_recognition_worker.isRunning():
            return
        
        if self.face_database is None:
            logger.error("Face database not initialized")
            return
        
        try:
            self.face_recognition_worker = FaceRecognitionWorker(
                face_database=self.face_database,
                confidence_threshold=Settings.get_face_recognition_confidence_threshold(),
                detection_confidence=Settings.get_face_recognition_detection_confidence(),
                use_gpu=Settings.get_face_recognition_use_gpu(),
                frame_skip=Settings.get_face_recognition_frame_skip()
            )
            self.face_recognition_worker.faces_detected.connect(self.on_faces_detected)
            self.face_recognition_worker.start()
            logger.info("Face recognition worker started")
        except Exception as e:
            logger.error(f"Error starting face recognition worker: {e}")
    
    def stop_face_recognition_worker(self):
        """Stop the face recognition worker thread."""
        if self.face_recognition_worker is not None:
            self.face_recognition_worker.stop()
            self.face_recognition_worker = None
            logger.info("Face recognition worker stopped")
    
    def enable_face_recognition(self):
        """Enable or disable face recognition based on menu action state."""
        if not self.camera_thread or not self.camera_thread.isRunning():
            self.enable_face_recognition_action.setChecked(False)
            QMessageBox.warning(
                self,
                "Face Recognition",
                "Please connect to camera first before enabling face recognition."
            )
            return
        
        self.face_recognition_enabled = self.enable_face_recognition_action.isChecked()
        
        if self.face_recognition_enabled:
            self.start_face_recognition_worker()
            self.statusBar().showMessage("Face recognition enabled")
        else:
            self.stop_face_recognition_worker()
            self.detected_faces = []
            self.statusBar().showMessage("Face recognition disabled")
            # Redraw frame without face overlays
            if self.current_frame is not None:
                self.draw_frame_with_faces(self.current_frame, [])
    
    def on_faces_detected(self, faces: list):
        """Handle face detection results from worker thread."""
        self.detected_faces = faces
        # Redraw current frame with face overlays
        if self.current_frame is not None:
            self.draw_frame_with_faces(self.current_frame, faces)
    
    def draw_frame_with_faces(self, frame: np.ndarray, faces: list):
        """Draw frame with face detection overlays."""
        # Create a copy for drawing
        display_frame = frame.copy()
        
        # Draw bounding boxes and labels
        for face_info in faces:
            x, y, w, h = face_info['bbox']
            name = face_info['name']
            confidence = face_info.get('confidence', 0.0)
            
            # Choose color based on recognition status
            if name == "Unknown":
                color = (0, 165, 255)  # Orange for unknown
            else:
                color = (0, 255, 0)  # Green for recognized
            
            # Draw bounding box
            cv2.rectangle(display_frame, (x, y), (x + w, y + h), color, 2)
            
            # Prepare label text
            if name == "Unknown":
                label = "Unknown"
            else:
                label = f"{name} ({confidence:.2f})"
            
            # Draw label background
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            label_y = max(y - 10, label_size[1] + 10)
            cv2.rectangle(
                display_frame,
                (x, label_y - label_size[1] - 5),
                (x + label_size[0] + 10, label_y + 5),
                color,
                -1
            )
            
            # Draw label text
            cv2.putText(
                display_frame,
                label,
                (x + 5, label_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )
        
        # Convert to QPixmap and display
        height, width, channel = display_frame.shape
        bytes_per_line = 3 * width
        q_image = QImage(display_frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
        pixmap = QPixmap.fromImage(q_image)
        
        scaled_pixmap = pixmap.scaled(
            self.video_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.video_label.setPixmap(scaled_pixmap)
    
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
        
        # Stop face recognition worker
        self.stop_face_recognition_worker()
        self.detected_faces = []
        self.current_frame = None
        
        self.connect_btn.setText("Connect Camera")
        self.start_recording_action.setEnabled(False)
        self.stop_recording_action.setEnabled(False)
        self.enable_face_recognition_action.setEnabled(False)
        self.add_face_action.setEnabled(False)
        self.recording_indicator.setVisible(False)
        self.video_label.setText("Camera not connected")
        self.status_label.setText("Status: Disconnected")
        self.statusBar().showMessage("Disconnected")
        self.update_timer.stop()
        
        # Clean up PTZ controller
        self.cleanup_ptz_controller()
        if self.ptz_window:
            self.ptz_window.set_ptz_controller(None)
    
    def on_frame_ready(self, frame: np.ndarray):
        # Store current frame
        self.current_frame = frame.copy()
        
        # Send frame to face recognition worker if enabled
        if self.face_recognition_enabled and self.face_recognition_worker is not None:
            self.face_recognition_worker.add_frame(frame)
        
        # Draw frame with face overlays if available, otherwise draw plain frame
        if self.detected_faces and self.face_recognition_enabled:
            self.draw_frame_with_faces(frame, self.detected_faces)
        else:
            # Draw plain frame without overlays
            height, width, channel = frame.shape
            bytes_per_line = 3 * width
            q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
            pixmap = QPixmap.fromImage(q_image)
            
            scaled_pixmap = pixmap.scaled(
                self.video_label.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            self.video_label.setPixmap(scaled_pixmap)
    
    def on_connection_status_changed(self, connected: bool):
        if connected:
            self.connect_btn.setText("Disconnect Camera")
            self.connect_btn.setEnabled(True)
            self.start_recording_action.setEnabled(True)
            self.enable_face_recognition_action.setEnabled(True)
            self.add_face_action.setEnabled(True)
            self.status_label.setText("Status: Connected")
            self.status_label.setStyleSheet("color: #4caf50; padding: 5px;")
            self.statusBar().showMessage("Camera connected")
            self.update_timer.start(33)
            
            # Start face recognition if enabled
            if self.face_recognition_enabled:
                self.start_face_recognition_worker()
            
            self.init_ptz_controller()
        else:
            self.connect_btn.setText("Connect Camera")
            self.connect_btn.setEnabled(True)
            self.start_recording_action.setEnabled(False)
            self.stop_recording_action.setEnabled(False)
            self.enable_face_recognition_action.setEnabled(False)
            self.add_face_action.setEnabled(False)
            self.status_label.setText("Status: Disconnected")
            self.status_label.setStyleSheet("padding: 5px; color: #ffffff;")
            self.statusBar().showMessage("Camera disconnected")
            self.update_timer.stop()
            
            # Stop face recognition worker
            self.stop_face_recognition_worker()
            self.detected_faces = []
            self.current_frame = None
            
            self.cleanup_ptz_controller()
            if self.ptz_window:
                self.ptz_window.set_ptz_controller(None)
    
    def on_camera_error(self, error_msg: str):
        """Handle camera error."""
        self.connect_btn.setText("Connect Camera")
        self.connect_btn.setEnabled(True)
        self.start_recording_action.setEnabled(False)
        self.stop_recording_action.setEnabled(False)
        self.status_label.setText("Status: Error")
        self.status_label.setStyleSheet("color: #f44336; padding: 5px;")
        self.statusBar().showMessage(f"Error: {error_msg}")
        QMessageBox.critical(self, "Camera Error", f"Failed to connect to camera:\n{error_msg}")
    
    def start_recording(self):
        """Start recording."""
        if not self.camera_thread or not self.camera_thread.isRunning():
            return
        
        if self.camera_thread.start_recording():
            self.start_recording_action.setEnabled(False)
            self.stop_recording_action.setEnabled(True)
            self.recording_indicator.setVisible(True)
            self.statusBar().showMessage("Recording started")
        else:
            QMessageBox.warning(
                self,
                "Recording Error",
                "Failed to start recording. Camera may not be ready. Please wait for connection."
            )
    
    def stop_recording(self):
        """Stop recording."""
        if not self.camera_thread or not self.camera_thread.isRunning():
            return
        
        if self.camera_thread.is_recording():
            filename = self.camera_thread.stop_recording()
            self.start_recording_action.setEnabled(True)
            self.stop_recording_action.setEnabled(False)
            self.recording_indicator.setVisible(False)
            if filename:
                self.statusBar().showMessage(f"Recording saved: {filename}")
    
    def show_recordings_folder(self):
        """Open the recordings folder in the system file manager."""
        try:
            recordings_dir = Settings.get_recordings_dir()
            recordings_path = Path(recordings_dir).resolve()
            
            # Ensure the directory exists
            recordings_path.mkdir(parents=True, exist_ok=True)
            
            # Open folder based on operating system
            system = platform.system()
            
            if system == "Windows":
                # Windows: use os.startfile
                os.startfile(str(recordings_path))
            elif system == "Darwin":  # macOS
                # macOS: use open command
                subprocess.run(["open", str(recordings_path)])
            else:  # Linux and others
                # Linux: try xdg-open
                subprocess.run(["xdg-open", str(recordings_path)])
            
            logger.info(f"Opened recordings folder: {recordings_path}")
            self.statusBar().showMessage(f"Opened recordings folder")
        
        except Exception as e:
            logger.error(f"Error opening recordings folder: {e}")
            QMessageBox.warning(
                self,
                "Error",
                f"Failed to open recordings folder:\n{str(e)}"
            )
    
    def update_frame_display(self):
        """Update frame display (called by timer)."""
        # Frame updates are handled by on_frame_ready signal
        pass
    
    def set_rotation(self, rotation: int):
        self.display_rotation = rotation
        if self.ptz_window:
            self.ptz_window.set_rotation(rotation)
        if self.camera_thread and self.camera_thread.isRunning():
            was_recording = self.camera_thread.is_recording()
            if was_recording:
                filename = self.camera_thread.stop_recording()
                self.start_recording_action.setEnabled(True)
                self.stop_recording_action.setEnabled(False)
                self.recording_indicator.setVisible(False)
            
            self.camera_thread.set_rotation(rotation)
            
            if was_recording:
                QTimer.singleShot(100, lambda: self._restart_recording_after_rotation(filename))
            else:
                self.statusBar().showMessage(f"Rotation set to {rotation}°")
        else:
            self.statusBar().showMessage(f"Rotation set to {rotation}° (will apply on next connection)")
    
    def _restart_recording_after_rotation(self, previous_filename: Optional[str]):
        if self.camera_thread and self.camera_thread.isRunning():
            if self.camera_thread.start_recording():
                self.start_recording_action.setEnabled(False)
                self.stop_recording_action.setEnabled(True)
                self.recording_indicator.setVisible(True)
                msg = f"Rotation changed. Recording restarted."
                if previous_filename:
                    msg += f" Previous: {previous_filename}"
                self.statusBar().showMessage(msg)
            else:
                self.statusBar().showMessage("Rotation changed. Please restart recording manually.")
    
    def init_ptz_controller(self):
        try:
            if not Settings.get_camera_ip():
                logger.warning("Camera IP not configured. PTZ controls will be disabled.")
                if self.ptz_window:
                    self.ptz_window.set_ptz_controller(None)
                return
            
            self.ptz_controller = PTZController()
            if self.ptz_controller.setup_client():
                self.statusBar().showMessage("PTZ controller connected")
                logger.info("PTZ controller initialized successfully")
                if self.ptz_window:
                    self.ptz_window.set_ptz_controller(self.ptz_controller)
            else:
                self.statusBar().showMessage("PTZ controller failed to connect")
                logger.warning("PTZ controller failed to initialize")
                if self.ptz_window:
                    self.ptz_window.set_ptz_controller(None)
        except Exception as e:
            logger.error(f"Error initializing PTZ controller: {e}")
            self.statusBar().showMessage(f"PTZ error: {str(e)}")
            if self.ptz_window:
                self.ptz_window.set_ptz_controller(None)
    
    def cleanup_ptz_controller(self):
        if self.ptz_controller:
            self.ptz_controller = None
        if self.ptz_window:
            self.ptz_window.set_ptz_controller(None)
    
    def toggle_ptz_window(self):
        if self.ptz_window is None:
            self.ptz_window = PTZWindow(self.ptz_controller, self, rotation=self.display_rotation)
            self.ptz_window.set_ptz_controller(self.ptz_controller)
            self.ptz_window.show()
        else:
            if self.ptz_window.isVisible():
                self.ptz_window.hide()
            else:
                self.ptz_window.show()
                self.ptz_window.raise_()
                self.ptz_window.activateWindow()
    
    def show_add_face_dialog(self):
        """Show dialog to add a face to the database."""
        if not self.camera_thread or not self.camera_thread.isRunning():
            QMessageBox.warning(
                self,
                "Camera Not Connected",
                "Please connect to camera first before adding faces."
            )
            return
        
        if self.current_frame is None:
            QMessageBox.warning(
                self,
                "No Frame Available",
                "No video frame is currently available. Please wait for the camera to connect."
            )
            return
        
        if self.face_database is None:
            QMessageBox.warning(
                self,
                "Face Database Not Initialized",
                "Face database is not initialized. Please check the configuration."
            )
            return
        
        # Show the add face dialog
        dialog = AddFaceDialog(self.current_frame, self.face_database, self)
        
        # Check if user wants to capture a new frame
        result = dialog.exec_()
        if result == QDialog.Accepted and dialog.property("request_new_frame"):
            # User wants to capture a new frame - wait a moment and show dialog again
            QTimer.singleShot(500, self.show_add_face_dialog)
        elif result == QDialog.Accepted:
            # Face was added successfully - reload the worker if it's running
            if self.face_recognition_worker is not None and self.face_recognition_worker.isRunning():
                # Restart worker to reload database
                was_enabled = self.face_recognition_enabled
                self.stop_face_recognition_worker()
                if was_enabled:
                    self.start_face_recognition_worker()
    
    def closeEvent(self, event):
        if self.camera_thread and self.camera_thread.isRunning():
            self.disconnect_camera()
        self.stop_face_recognition_worker()
        self.cleanup_ptz_controller()
        if self.ptz_window:
            self.ptz_window.close()
        event.accept()

