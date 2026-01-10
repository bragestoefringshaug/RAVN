"""Face recognition module for security camera system."""
from .face_detector import FaceRecognitionWorker
from .face_database import FaceDatabase

__all__ = ['FaceRecognitionWorker', 'FaceDatabase']
