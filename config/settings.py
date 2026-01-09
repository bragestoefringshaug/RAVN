import os
from dotenv import load_dotenv
from typing import Optional

load_dotenv()
class Settings:
    
    # RTSP Configuration
    RTSP_URL: str = os.getenv(
        "RTSP_URL",
        str(os.getenv("RTSP_URL"))
    )

    # Recording Configuration
    RECORDINGS_DIR: str = "recordings"
    RECORDING_FPS: int = 30
    RECORDING_CODEC: str = "mp4v"
    
    # Camera Configuration
    CAMERA_TIMEOUT: int = 5  # seconds
    FRAME_WIDTH: Optional[int] = None  # None = use camera default
    FRAME_HEIGHT: Optional[int] = None  # None = use camera default
    
    # Display Configuration
    DISPLAY_ROTATION: int = 0  # 0 = normal, 90 = clockwise, 180 = upside down, 270 = counter-clockwise
    
    # Logo/Icon Configuration
    LOGO_PATH: str = "resources/RAVN.png"
    ICONS_DIR: str = "resources/icons/"
    
    @classmethod
    def get_rtsp_url(cls) -> str:
        return cls.RTSP_URL
    
    @classmethod
    def get_recordings_dir(cls) -> str:
        # Ensure directory exists
        os.makedirs(cls.RECORDINGS_DIR, exist_ok=True)
        return cls.RECORDINGS_DIR
    
    @classmethod
    def get_display_rotation(cls) -> int:
        return cls.DISPLAY_ROTATION
    
    @classmethod
    def get_logo_path(cls) -> str:
        return cls.LOGO_PATH
    
    @classmethod
    def get_icons_dir(cls) -> str:
        return cls.ICONS_DIR

