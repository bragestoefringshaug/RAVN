"""Camera capture module for security system."""
import cv2
import numpy as np
import logging
from typing import Optional, Tuple
from datetime import datetime
import os

from config.settings import Settings

logger = logging.getLogger(__name__)


class CameraCapture:
    """Handles camera capture with proper resource management."""
    
    def __init__(self, rtsp_url: Optional[str] = None):
        """
        Initialize camera capture.
        
        Args:
            rtsp_url: RTSP URL for camera. If None, uses Settings.RTSP_URL
        """
        self.rtsp_url = rtsp_url or Settings.get_rtsp_url()
        self.cap: Optional[cv2.VideoCapture] = None
        self.is_connected = False
        self.current_frame: Optional[np.ndarray] = None
        self.frame_width: Optional[int] = None
        self.frame_height: Optional[int] = None
    
    def __enter__(self):
        """Context manager entry."""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop()
        return False
    
    def start(self) -> bool:
        """
        Start camera capture.
        
        Returns:
            True if connection successful, False otherwise
        """
        if self.cap is not None:
            logger.warning("Camera already started")
            return self.is_connected
        
        try:
            self.cap = cv2.VideoCapture(self.rtsp_url)
            
            # Note: CAP_PROP_TIMEOUT is not available in standard OpenCV
            # Connection timeout is handled by the read() method behavior
            
            # Set frame dimensions if specified
            if Settings.FRAME_WIDTH:
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, Settings.FRAME_WIDTH)
            if Settings.FRAME_HEIGHT:
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, Settings.FRAME_HEIGHT)
            
            # Test connection by reading a frame
            ret, frame = self.cap.read()
            if ret and frame is not None:
                self.is_connected = True
                self.frame_height, self.frame_width = frame.shape[:2]
                logger.info(f"Camera connected: {self.frame_width}x{self.frame_height}")
                return True
            else:
                logger.error("Failed to read initial frame from camera")
                self.stop()
                return False
                
        except Exception as e:
            logger.error(f"Error starting camera: {e}")
            self.stop()
            return False
    
    def stop(self):
        """Stop camera capture and release resources."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.is_connected = False
        self.current_frame = None
        logger.info("Camera stopped")
    
    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """
        Read a frame from the camera.
        
        Returns:
            Tuple of (success, frame). Frame is None if read failed.
        """
        if not self.is_connected or self.cap is None:
            return False, None
        
        try:
            ret, frame = self.cap.read()
            if ret and frame is not None:
                self.current_frame = frame
                return True, frame
            else:
                # Connection may have been lost
                self.is_connected = False
                logger.warning("Failed to read frame, connection may be lost")
                return False, None
        except Exception as e:
            logger.error(f"Error reading frame: {e}")
            self.is_connected = False
            return False, None
    
    def get_current_frame(self) -> Optional[np.ndarray]:
        """Get the last successfully read frame."""
        return self.current_frame
    
    def get_frame_dimensions(self) -> Tuple[Optional[int], Optional[int]]:
        """Get frame dimensions (width, height)."""
        return self.frame_width, self.frame_height
    
    def get_connection_status(self) -> bool:
        """Get current connection status."""
        return self.is_connected


class RecordingService:
    """Handles video recording functionality."""
    
    def __init__(self, output_dir: Optional[str] = None):
        """
        Initialize recording service.
        
        Args:
            output_dir: Directory to save recordings. If None, uses Settings.RECORDINGS_DIR
        """
        self.output_dir = output_dir or Settings.get_recordings_dir()
        self.writer: Optional[cv2.VideoWriter] = None
        self.is_recording = False
        self.current_filename: Optional[str] = None
        self.fps = Settings.RECORDING_FPS
        self.codec = None
        self.frame_width: Optional[int] = None
        self.frame_height: Optional[int] = None
    
    def start_recording(self, frame_width: int, frame_height: int) -> bool:
        """
        Start recording video.
        
        Args:
            frame_width: Width of frames to record
            frame_height: Height of frames to record
            
        Returns:
            True if recording started successfully, False otherwise
        """
        if self.is_recording:
            logger.warning("Recording already in progress")
            return True
        
        try:
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.current_filename = os.path.join(
                self.output_dir,
                f"recording_{timestamp}.mp4"
            )
            
            self.frame_width = frame_width
            self.frame_height = frame_height
            
            # Use H.264 codec (XVID for compatibility, or use 'avc1' if available)
            # Try different codecs for compatibility
            codec_options = ['mp4v', 'XVID', 'avc1', 'H264']
            fourcc = None
            
            for codec_str in codec_options:
                fourcc = cv2.VideoWriter_fourcc(*codec_str)
                self.writer = cv2.VideoWriter(
                    self.current_filename,
                    fourcc,
                    self.fps,
                    (frame_width, frame_height)
                )
                if self.writer.isOpened():
                    self.codec = codec_str
                    break
                else:
                    self.writer.release()
                    self.writer = None
            
            if self.writer is None or not self.writer.isOpened():
                logger.error("Failed to initialize video writer")
                return False
            
            self.is_recording = True
            logger.info(f"Recording started: {self.current_filename} ({codec_str})")
            return True
            
        except Exception as e:
            logger.error(f"Error starting recording: {e}")
            if self.writer is not None:
                self.writer.release()
                self.writer = None
            return False
    
    def stop_recording(self) -> Optional[str]:
        """
        Stop recording video.
        
        Returns:
            Filename of the recorded video, or None if no recording was active
        """
        if not self.is_recording:
            return None
        
        filename = self.current_filename
        self.is_recording = False
        
        if self.writer is not None:
            self.writer.release()
            self.writer = None
        
        logger.info(f"Recording stopped: {filename}")
        return filename
    
    def write_frame(self, frame) -> bool:
        """
        Write a frame to the current recording.
        
        Args:
            frame: Frame to write (numpy array)
            
        Returns:
            True if frame written successfully, False otherwise
        """
        if not self.is_recording or self.writer is None:
            return False
        
        try:
            # Ensure frame matches recording dimensions
            if frame.shape[1] != self.frame_width or frame.shape[0] != self.frame_height:
                frame = cv2.resize(frame, (self.frame_width, self.frame_height))
            
            self.writer.write(frame)
            return True
        except Exception as e:
            logger.error(f"Error writing frame: {e}")
            return False
    
    def get_recording_status(self) -> bool:
        """Get current recording status."""
        return self.is_recording
    
    def get_current_filename(self) -> Optional[str]:
        """Get filename of current recording."""
        return self.current_filename
