"""Face detection and recognition using OpenCV DNN."""
import cv2
import numpy as np
import logging
import queue
from typing import Optional, List, Tuple, Dict
from PyQt5.QtCore import QThread, pyqtSignal
from pathlib import Path

from .face_database import FaceDatabase

logger = logging.getLogger(__name__)


class FaceRecognitionWorker(QThread):
    """Worker thread for asynchronous face detection and recognition."""
    
    faces_detected = pyqtSignal(list)  # Signal emitted with list of detected faces with info
    
    def __init__(
        self,
        face_database: FaceDatabase,
        confidence_threshold: float = 0.6,
        detection_confidence: float = 0.5,
        use_gpu: bool = False,
        frame_skip: int = 3
    ):
        super().__init__()
        self.face_database = face_database
        self.confidence_threshold = confidence_threshold
        self.detection_confidence = detection_confidence
        self.use_gpu = use_gpu
        self.frame_skip = frame_skip
        self.frame_counter = 0
        
        self.running = False
        self.frame_queue = queue.Queue(maxsize=5)  # Limit queue size to prevent memory buildup
        
        # Initialize face detector
        self.face_net = None
        self.embedding_net = None
        self.load_models()
    
    def load_models(self):
        """Load OpenCV DNN models for face detection and recognition."""
        try:
            # Try to load OpenCV's face detector
            # Using OpenCV's built-in DNN face detector
            model_path = self._get_model_path()
            
            if model_path and model_path.exists():
                # Load face detection model
                self.face_net = cv2.dnn.readNetFromTensorflow(
                    str(model_path / "opencv_face_detector_uint8.pb"),
                    str(model_path / "opencv_face_detector.pbtxt")
                )
                
                if self.use_gpu:
                    self.face_net.setPreferableBackend(cv2.dnn.DNN_BACKEND_CUDA)
                    self.face_net.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
                else:
                    self.face_net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                    self.face_net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                
                logger.info("Face detection model loaded successfully")
            else:
                # Fallback to Haar Cascade if DNN model not available
                self.face_net = None  # Explicitly set to None
                cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
                if self.face_cascade.empty():
                    logger.warning("Could not load Haar Cascade, face detection may not work")
                else:
                    logger.info("Using Haar Cascade for face detection (fallback)")
            
            # Initialize simple face encoding (using face region features)
            # For production, you might want to use a proper embedding model
            logger.info("Face recognition models initialized")
            
        except Exception as e:
            logger.error(f"Error loading face detection models: {e}")
            # Fallback to Haar Cascade
            self.face_net = None  # Explicitly set to None
            try:
                cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
                if not self.face_cascade.empty():
                    logger.info("Using Haar Cascade fallback")
                else:
                    logger.error("Failed to load Haar Cascade fallback")
            except Exception as e2:
                logger.error(f"Failed to load fallback cascade: {e2}")
    
    def _get_model_path(self) -> Optional[Path]:
        """Get path to face detection models."""
        # Check common locations for OpenCV face detector models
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
                    return path
        
        return None
    
    def detect_faces_dnn(self, frame: np.ndarray) -> List[Tuple[int, int, int, int, float]]:
        """Detect faces using OpenCV DNN."""
        faces = []
        
        if self.face_net is None:
            return faces
        
        try:
            h, w = frame.shape[:2]
            blob = cv2.dnn.blobFromImage(
                frame, 1.0, (300, 300),
                [104, 117, 123], False, False
            )
            
            self.face_net.setInput(blob)
            detections = self.face_net.forward()
            
            for i in range(detections.shape[2]):
                confidence = detections[0, 0, i, 2]
                
                if confidence > self.detection_confidence:
                    x1 = int(detections[0, 0, i, 3] * w)
                    y1 = int(detections[0, 0, i, 4] * h)
                    x2 = int(detections[0, 0, i, 5] * w)
                    y2 = int(detections[0, 0, i, 6] * h)
                    
                    faces.append((x1, y1, x2 - x1, y2 - y1, confidence))
        
        except Exception as e:
            logger.error(f"Error in DNN face detection: {e}")
        
        return faces
    
    def detect_faces_cascade(self, frame: np.ndarray) -> List[Tuple[int, int, int, int, float]]:
        """Detect faces using Haar Cascade (fallback)."""
        faces = []
        
        if not hasattr(self, 'face_cascade') or self.face_cascade.empty():
            return faces
        
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            detected = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
            )
            
            for (x, y, w, h) in detected:
                faces.append((x, y, w, h, 1.0))  # Cascade doesn't provide confidence
        
        except Exception as e:
            logger.error(f"Error in Cascade face detection: {e}")
        
        return faces
    
    def extract_face_encoding(self, face_roi: np.ndarray) -> np.ndarray:
        """
        Extract face encoding/embedding from face region.
        This is a simplified version - for production, use a proper embedding model.
        """
        try:
            # Resize to standard size for encoding
            face_resized = cv2.resize(face_roi, (128, 128))
            
            # Convert to grayscale
            gray = cv2.cvtColor(face_resized, cv2.COLOR_BGR2GRAY) if len(face_resized.shape) == 3 else face_resized
            
            # Simple feature extraction using histogram and basic features
            # In production, replace this with a proper face embedding model
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist = hist.flatten() / (hist.sum() + 1e-7)  # Normalize
            
            # Add some spatial features
            features = []
            features.extend(hist[:64])  # Use first 64 bins
            
            # Add mean and std
            features.append(gray.mean() / 255.0)
            features.append(gray.std() / 255.0)
            
            # Add some edge features
            edges = cv2.Canny(gray, 50, 150)
            features.append(edges.mean() / 255.0)
            
            encoding = np.array(features, dtype=np.float32)
            
            # Normalize
            norm = np.linalg.norm(encoding)
            if norm > 0:
                encoding = encoding / norm
            
            return encoding
            
        except Exception as e:
            logger.error(f"Error extracting face encoding: {e}")
            # Return a zero vector as fallback
            return np.zeros(66, dtype=np.float32)
    
    def process_frame(self, frame: np.ndarray) -> List[Dict]:
        """Process a frame to detect and recognize faces."""
        results = []
        
        # Detect faces
        if self.face_net is not None:
            faces = self.detect_faces_dnn(frame)
        else:
            faces = self.detect_faces_cascade(frame)
        
        # Process each detected face
        for (x, y, w, h, conf) in faces:
            # Extract face region
            face_roi = frame[y:y+h, x:x+w]
            
            if face_roi.size == 0:
                continue
            
            # Extract encoding
            encoding = self.extract_face_encoding(face_roi)
            
            # Match against database
            match = self.face_database.match_face(encoding, self.confidence_threshold)
            
            if match:
                name, confidence = match
            else:
                name = "Unknown"
                confidence = 0.0
            
            results.append({
                'bbox': (x, y, w, h),
                'name': name,
                'confidence': confidence,
                'detection_confidence': conf
            })
        
        return results
    
    def add_frame(self, frame: np.ndarray):
        """Add a frame to the processing queue."""
        if not self.running:
            return
        
        # Skip frames based on frame_skip setting
        self.frame_counter += 1
        if self.frame_counter % (self.frame_skip + 1) != 0:
            return
        
        try:
            # Non-blocking put - drop frame if queue is full
            self.frame_queue.put_nowait(frame.copy())
        except queue.Full:
            # Queue is full, skip this frame
            pass
    
    def run(self):
        """Main worker loop."""
        self.running = True
        logger.info("Face recognition worker started")
        
        while self.running:
            try:
                # Get frame from queue with timeout
                try:
                    frame = self.frame_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                
                # Process frame
                results = self.process_frame(frame)
                
                # Emit results
                if results:
                    self.faces_detected.emit(results)
                
            except Exception as e:
                logger.error(f"Error in face recognition worker: {e}")
        
        logger.info("Face recognition worker stopped")
    
    def stop(self):
        """Stop the worker thread."""
        self.running = False
        # Clear queue
        while not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except queue.Empty:
                break
        self.wait()
