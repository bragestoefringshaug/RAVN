"""Dialog for adding faces to the face recognition database."""
import cv2
import logging
import numpy as np
from typing import Optional, List, Tuple
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QMessageBox, QListWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPixmap

from src.face_recognition.face_database import FaceDatabase
from src.face_recognition.face_detector import FaceRecognitionWorker

logger = logging.getLogger(__name__)


class AddFaceDialog(QDialog):
    """Dialog for adding a face to the face recognition database."""
    
    def __init__(self, frame: np.ndarray, face_database: FaceDatabase, parent=None):
        super().__init__(parent)
        self.frame = frame.copy()
        self.face_database = face_database
        self.selected_face_index = -1
        self.detected_faces_data = []  # Store face regions and encodings
        
        self.setWindowTitle("Add Face to Database")
        self.setMinimumSize(600, 500)
        self.setModal(True)
        
        self.init_ui()
        self.detect_faces_in_frame()
        self.apply_dark_theme()
    
    def init_ui(self):
        """Initialize the UI components."""
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # Instructions label
        instructions = QLabel(
            "Detected faces in the current frame. Select a face and enter a name to add it to the database."
        )
        instructions.setWordWrap(True)
        instructions.setStyleSheet("padding: 10px; color: #ffffff;")
        main_layout.addWidget(instructions)
        
        # Frame display and face list layout
        content_layout = QHBoxLayout()
        
        # Left side: Frame preview with detected faces
        frame_layout = QVBoxLayout()
        self.frame_label = QLabel()
        self.frame_label.setAlignment(Qt.AlignCenter)
        self.frame_label.setMinimumSize(400, 300)
        self.frame_label.setStyleSheet(
            "background-color: #1a1a1a; border: 2px solid #3d3d3d; border-radius: 4px;"
        )
        frame_layout.addWidget(self.frame_label)
        content_layout.addLayout(frame_layout, 2)
        
        # Right side: Face list and controls
        controls_layout = QVBoxLayout()
        
        faces_label = QLabel("Detected Faces:")
        faces_label.setStyleSheet("font-weight: bold; color: #ffffff;")
        controls_layout.addWidget(faces_label)
        
        self.faces_list = QListWidget()
        self.faces_list.setMaximumWidth(200)
        self.faces_list.itemSelectionChanged.connect(self.on_face_selected)
        controls_layout.addWidget(self.faces_list)
        
        # Name input
        name_label = QLabel("Name:")
        name_label.setStyleSheet("color: #ffffff; margin-top: 10px;")
        controls_layout.addWidget(name_label)
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter person's name")
        self.name_input.setStyleSheet(
            "background-color: #2d2d2d; color: #ffffff; border: 1px solid #3d3d3d; "
            "border-radius: 4px; padding: 5px;"
        )
        self.name_input.textChanged.connect(self.update_add_button_state)
        controls_layout.addWidget(self.name_input)
        
        content_layout.addLayout(controls_layout, 1)
        main_layout.addLayout(content_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.capture_btn = QPushButton("Capture New Frame")
        self.capture_btn.clicked.connect(self.capture_new_frame)
        button_layout.addWidget(self.capture_btn)
        
        self.add_btn = QPushButton("Add Face")
        self.add_btn.clicked.connect(self.add_selected_face)
        self.add_btn.setEnabled(False)
        self.add_btn.setStyleSheet(
            "background-color: #4caf50; color: #ffffff; font-weight: bold; padding: 8px 16px;"
        )
        button_layout.addWidget(self.add_btn)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)
        
        main_layout.addLayout(button_layout)
        
        self.setLayout(main_layout)
    
    def apply_dark_theme(self):
        """Apply dark theme styling."""
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e1e;
                color: #ffffff;
            }
            QLabel {
                color: #ffffff;
            }
            QListWidget {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                border-radius: 4px;
            }
            QListWidget::item {
                padding: 5px;
            }
            QListWidget::item:selected {
                background-color: #4caf50;
                color: #ffffff;
            }
            QLineEdit {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                border-radius: 4px;
                padding: 5px;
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
            }
        """)
    
    def detect_faces_in_frame(self):
        """Detect faces in the current frame and extract encodings."""
        try:
            import cv2
            from config.settings import Settings
            
            # Simple face detection using Haar Cascade (always available)
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            
            if face_cascade.empty():
                # Try DNN if available
                faces = self._detect_faces_dnn()
            else:
                # Use Haar Cascade
                gray = cv2.cvtColor(self.frame, cv2.COLOR_BGR2GRAY)
                detected = face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
                )
                faces = [(x, y, w, h, 1.0) for (x, y, w, h) in detected]
            
            # Extract face regions and encodings
            self.detected_faces_data = []
            temp_worker = None
            
            for (x, y, w, h, conf) in faces:
                face_roi = self.frame[y:y+h, x:x+w]
                
                if face_roi.size > 0:
                    # Create a temporary worker just for encoding extraction
                    if temp_worker is None:
                        temp_worker = FaceRecognitionWorker(
                            face_database=self.face_database,
                            confidence_threshold=0.0,
                            detection_confidence=0.3,
                            use_gpu=Settings.get_face_recognition_use_gpu(),
                            frame_skip=0
                        )
                    
                    # Extract encoding
                    encoding = temp_worker.extract_face_encoding(face_roi)
                    self.detected_faces_data.append({
                        'bbox': (x, y, w, h),
                        'encoding': encoding,
                        'roi': face_roi
                    })
            
            # Update UI
            self.update_face_list()
            self.draw_frame_with_faces()
            
            if len(self.detected_faces_data) == 0:
                QMessageBox.information(
                    self,
                    "No Faces Detected",
                    "No faces were detected in the current frame. Please try capturing a new frame."
                )
        
        except Exception as e:
            logger.error(f"Error detecting faces: {e}")
            QMessageBox.critical(
                self,
                "Error",
                f"Failed to detect faces: {str(e)}"
            )
    
    def _detect_faces_dnn(self):
        """Try to detect faces using DNN if available."""
        try:
            import cv2
            from pathlib import Path
            
            # Try to find DNN model
            model_path = None
            possible_paths = [
                Path(__file__).parent.parent.parent / "models",
                Path(__file__).parent / "models",
                Path.home() / ".opencv" / "models",
            ]
            
            for path in possible_paths:
                if path.exists():
                    pb_file = path / "opencv_face_detector_uint8.pb"
                    pbtxt_file = path / "opencv_face_detector.pbtxt"
                    if pb_file.exists() and pbtxt_file.exists():
                        model_path = path
                        break
            
            if model_path is None:
                return []
            
            # Load and use DNN model
            face_net = cv2.dnn.readNetFromTensorflow(
                str(model_path / "opencv_face_detector_uint8.pb"),
                str(model_path / "opencv_face_detector.pbtxt")
            )
            
            h, w = self.frame.shape[:2]
            blob = cv2.dnn.blobFromImage(
                self.frame, 1.0, (300, 300),
                [104, 117, 123], False, False
            )
            
            face_net.setInput(blob)
            detections = face_net.forward()
            
            faces = []
            for i in range(detections.shape[2]):
                confidence = detections[0, 0, i, 2]
                
                if confidence > 0.3:  # Lower threshold for detection
                    x1 = int(detections[0, 0, i, 3] * w)
                    y1 = int(detections[0, 0, i, 4] * h)
                    x2 = int(detections[0, 0, i, 5] * w)
                    y2 = int(detections[0, 0, i, 6] * h)
                    
                    faces.append((x1, y1, x2 - x1, y2 - y1, confidence))
            
            return faces
        
        except Exception as e:
            logger.warning(f"Could not use DNN detection: {e}")
            return []
    
    def update_face_list(self):
        """Update the face list widget."""
        self.faces_list.clear()
        
        for i, face_data in enumerate(self.detected_faces_data):
            item = QListWidgetItem(f"Face {i + 1}")
            self.faces_list.addItem(item)
        
        if len(self.detected_faces_data) > 0:
            self.faces_list.setCurrentRow(0)
            self.selected_face_index = 0
    
    def on_face_selected(self):
        """Handle face selection in the list."""
        current_item = self.faces_list.currentItem()
        if current_item:
            self.selected_face_index = self.faces_list.currentRow()
            self.draw_frame_with_faces()
            self.update_add_button_state()
    
    def draw_frame_with_faces(self):
        """Draw the frame with detected faces highlighted."""
        display_frame = self.frame.copy()
        
        for i, face_data in enumerate(self.detected_faces_data):
            x, y, w, h = face_data['bbox']
            
            # Highlight selected face differently
            if i == self.selected_face_index:
                color = (0, 255, 0)  # Green for selected
                thickness = 3
            else:
                color = (0, 165, 255)  # Orange for others
                thickness = 2
            
            # Draw bounding box
            cv2.rectangle(display_frame, (x, y), (x + w, y + h), color, thickness)
            
            # Draw label
            label = f"Face {i + 1}"
            if i == self.selected_face_index:
                label += " (Selected)"
            
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            label_y = max(y - 10, label_size[1] + 10)
            cv2.rectangle(
                display_frame,
                (x, label_y - label_size[1] - 5),
                (x + label_size[0] + 10, label_y + 5),
                color,
                -1
            )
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
        
        # Scale to fit label while maintaining aspect ratio
        scaled_pixmap = pixmap.scaled(
            self.frame_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.frame_label.setPixmap(scaled_pixmap)
    
    def update_add_button_state(self):
        """Update the add button enabled state."""
        name = self.name_input.text().strip()
        has_selection = self.selected_face_index >= 0 and self.selected_face_index < len(self.detected_faces_data)
        self.add_btn.setEnabled(has_selection and len(name) > 0)
    
    def capture_new_frame(self):
        """Request a new frame from the parent window."""
        # This will be handled by the parent window
        self.accept()  # Return with a special code to request new frame
        self.setProperty("request_new_frame", True)
    
    def add_selected_face(self):
        """Add the selected face to the database."""
        if self.selected_face_index < 0 or self.selected_face_index >= len(self.detected_faces_data):
            QMessageBox.warning(self, "Error", "Please select a face to add.")
            return
        
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Error", "Please enter a name for the face.")
            return
        
        try:
            face_data = self.detected_faces_data[self.selected_face_index]
            encoding = face_data['encoding']
            
            # Add to database
            success = self.face_database.add_face(name, encoding)
            
            if success:
                QMessageBox.information(
                    self,
                    "Success",
                    f"Face '{name}' has been added to the database successfully!"
                )
                self.accept()
            else:
                QMessageBox.warning(
                    self,
                    "Error",
                    "Failed to save the face to the database."
                )
        
        except Exception as e:
            logger.error(f"Error adding face to database: {e}")
            QMessageBox.critical(
                self,
                "Error",
                f"Failed to add face: {str(e)}"
            )
