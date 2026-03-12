"""Face database for storing and matching known faces."""
import pickle
import os
import logging
import numpy as np
from typing import Dict, List, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class FaceDatabase:
    """Manages a database of known faces for recognition."""
    
    def __init__(self, database_path: str = "face_database.pkl"):
        self.database_path = database_path
        self.known_faces: Dict[str, List[np.ndarray]] = {}
        self.load_database()
    
    def load_database(self) -> bool:
        """Load face database from file."""
        try:
            if os.path.exists(self.database_path):
                with open(self.database_path, 'rb') as f:
                    self.known_faces = pickle.load(f)
                logger.info(f"Loaded {len(self.known_faces)} known faces from database")
                return True
            else:
                logger.info("No existing face database found, starting fresh")
                self.known_faces = {}
                return False
        except Exception as e:
            logger.error(f"Error loading face database: {e}")
            self.known_faces = {}
            return False
    
    def save_database(self) -> bool:
        """Save face database to file."""
        try:
            # Ensure directory exists
            db_dir = os.path.dirname(self.database_path)
            if db_dir and not os.path.exists(db_dir):
                os.makedirs(db_dir, exist_ok=True)
            
            with open(self.database_path, 'wb') as f:
                pickle.dump(self.known_faces, f)
            logger.info(f"Saved {len(self.known_faces)} known faces to database")
            return True
        except Exception as e:
            logger.error(f"Error saving face database: {e}")
            return False
    
    def add_face(self, name: str, encoding: np.ndarray) -> bool:
        """Add a face encoding to the database."""
        if name not in self.known_faces:
            self.known_faces[name] = []
        
        self.known_faces[name].append(encoding)
        logger.info(f"Added face encoding for '{name}' (total: {len(self.known_faces[name])})")
        return self.save_database()
    
    def remove_face(self, name: str) -> bool:
        """Remove all encodings for a person from the database."""
        if name in self.known_faces:
            del self.known_faces[name]
            logger.info(f"Removed '{name}' from database")
            return self.save_database()
        return False
    
    def get_all_names(self) -> List[str]:
        """Get list of all known person names."""
        return list(self.known_faces.keys())
    
    def match_face(self, encoding: np.ndarray, confidence_threshold: float = 0.6) -> Optional[Tuple[str, float]]:
        """
        Match a face encoding against the database.
        
        Args:
            encoding: Face encoding to match
            confidence_threshold: Minimum confidence for a match
            
        Returns:
            Tuple of (name, confidence) if match found, None otherwise
        """
        if not self.known_faces:
            return None
        
        best_match = None
        best_distance = float('inf')
        
        for name, encodings in self.known_faces.items():
            for known_encoding in encodings:
                # Calculate Euclidean distance
                distance = np.linalg.norm(encoding - known_encoding)
                
                if distance < best_distance:
                    best_distance = distance
                    best_match = name
        
        if best_match is not None:
            # Convert distance to confidence (lower distance = higher confidence)
            # Using a simple conversion: confidence = 1 / (1 + distance)
            confidence = 1.0 / (1.0 + best_distance)
            
            if confidence >= confidence_threshold:
                return (best_match, confidence)
        
        return None
    
    def get_face_count(self, name: Optional[str] = None) -> int:
        """Get count of face encodings for a person or total count."""
        if name:
            return len(self.known_faces.get(name, []))
        return sum(len(encodings) for encodings in self.known_faces.values())
