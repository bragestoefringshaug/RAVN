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
    
    # PTZ Configuration
    CAMERA_IP: str = os.getenv("CAMERA_IP", "")
    CAMERA_USERNAME: str = os.getenv("CAMERA_USERNAME", "admin")
    CAMERA_PASSWORD: str = os.getenv("CAMERA_PASSWORD", "")
    PTZ_PROTOCOL: str = os.getenv("PTZ_PROTOCOL", "ONVIF")  # ONVIF or HTTP
    ONVIF_PORT: int = int(os.getenv("ONVIF_PORT", "80"))
    PTZ_PAN_SPEED: float = float(os.getenv("PTZ_PAN_SPEED", "0.5"))  # Range: -1.0 to 1.0
    PTZ_TILT_SPEED: float = float(os.getenv("PTZ_TILT_SPEED", "0.5"))  # Range: -1.0 to 1.0
    PTZ_ZOOM_SPEED: float = float(os.getenv("PTZ_ZOOM_SPEED", "0.5"))  # Range: -1.0 to 1.0
    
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
    
    @classmethod
    def get_camera_ip(cls) -> str:
        return cls.CAMERA_IP
    
    @classmethod
    def get_camera_username(cls) -> str:
        return cls.CAMERA_USERNAME
    
    @classmethod
    def get_camera_password(cls) -> str:
        return cls.CAMERA_PASSWORD
    
    @classmethod
    def get_ptz_protocol(cls) -> str:
        return cls.PTZ_PROTOCOL
    
    @classmethod
    def get_onvif_port(cls) -> int:
        return cls.ONVIF_PORT
    
    @classmethod
    def get_ptz_pan_speed(cls) -> float:
        return cls.PTZ_PAN_SPEED
    
    @classmethod
    def get_ptz_tilt_speed(cls) -> float:
        return cls.PTZ_TILT_SPEED
    
    @classmethod
    def get_ptz_zoom_speed(cls) -> float:
        return cls.PTZ_ZOOM_SPEED

