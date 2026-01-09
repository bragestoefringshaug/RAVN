import os
from typing import Optional


class Settings:
    
    # RTSP Configuration
    RTSP_URL: str = os.getenv(
        "RTSP_URL",
        "rtsp://admin:Lmbhd2015@192.168.0.25:554/live"
    )

    # Recording Configuration
    RECORDINGS_DIR: str = "recordings"
    RECORDING_FPS: int = 30
    RECORDING_CODEC: str = "mp4v"
    
    # Camera Configuration
    CAMERA_TIMEOUT: int = 5  # seconds
    FRAME_WIDTH: Optional[int] = None  # None = use camera default
    FRAME_HEIGHT: Optional[int] = None  # None = use camera default
    
    @classmethod
    def get_rtsp_url(cls) -> str:
        return cls.RTSP_URL
    
    @classmethod
    def get_recordings_dir(cls) -> str:
        # Ensure directory exists
        os.makedirs(cls.RECORDINGS_DIR, exist_ok=True)
        return cls.RECORDINGS_DIR

