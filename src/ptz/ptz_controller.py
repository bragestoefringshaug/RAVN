from os import getenv
from onvif import ONVIFClient
import logging

logger = logging.getLogger(__name__)


class PTZController:
    def __init__(self):
        self.camera_ip = getenv("CAMERA_IP")
        self.camera_username = getenv("CAMERA_USERNAME")
        self.camera_password = getenv("CAMERA_PASSWORD")
        self.onvif_port = getenv("ONVIF_PORT")
        self.ptz_pan_speed = float(getenv("PTZ_PAN_SPEED", "0.5"))
        self.ptz_tilt_speed = float(getenv("PTZ_TILT_SPEED", "0.5"))
        self.client = None
        self.is_connected = False
        self.profile_token = None

    def setup_client(self):
        try:
            port = int(self.onvif_port) if self.onvif_port else 80
            self.client = ONVIFClient(
                self.camera_ip,
                port,
                self.camera_username,
                self.camera_password
            )
            
            try:
                media_service = self.client.media()
                profiles = media_service.GetProfiles()
                if profiles and len(profiles) > 0:
                    self.profile_token = profiles[0].token
                    logger.info(f"PTZ profile token: {self.profile_token}")
                else:
                    logger.warning("No profiles found for PTZ")
            except Exception as e:
                logger.warning(f"Could not get profile token: {e}")
            
            self.is_connected = True
            logger.info("PTZ client connected successfully")
            return self.client
        except Exception as e:
            logger.error(f"Failed to setup PTZ client: {e}")
            self.is_connected = False
            return None

    def _ensure_client(self):
        if self.client is None:
            return self.setup_client()
        return self.client

    def _move_ptz(self, pan_speed: float, tilt_speed: float):
        try:
            client = self._ensure_client()
            if client and self.profile_token:
                ptz_service = client.ptz()
                ptz_service.ContinuousMove(
                    ProfileToken=self.profile_token,
                    Velocity={'PanTilt': {'x': pan_speed, 'y': tilt_speed}}
                )
                return True
        except Exception as e:
            logger.error(f"PTZ movement error: {e}")
            return False

    def pan_left(self):
        return self._move_ptz(-abs(self.ptz_pan_speed), 0)

    def pan_right(self):
        return self._move_ptz(abs(self.ptz_pan_speed), 0)

    def tilt_up(self):
        return self._move_ptz(0, abs(self.ptz_tilt_speed))

    def tilt_down(self):
        return self._move_ptz(0, -abs(self.ptz_tilt_speed))

    def stop(self):
        try:
            if self.client and self.profile_token:
                ptz_service = self.client.ptz()
                ptz_service.Stop(ProfileToken=self.profile_token)
                return True
        except Exception as e:
            logger.error(f"PTZ stop error: {e}")
            return False


