"""Icon loading utility for the application."""
import os
import logging
from pathlib import Path
from typing import Optional
from PyQt5.QtGui import QIcon, QPixmap

from config.settings import Settings

logger = logging.getLogger(__name__)


def load_app_icon() -> QIcon:
    """
    Load application icon from resources.
    
    Tries to load from icons directory first, then falls back to logo.png.
    
    Returns:
        QIcon object with the application icon, or empty QIcon if not found
    """
    project_root = Path(__file__).parent.parent.parent
    icons_dir = project_root / Settings.get_icons_dir()
    logo_path = project_root / Settings.get_logo_path()
    
    icon = QIcon()
    
    # Try to load specific icon sizes from icons directory
    icon_sizes = [16, 32, 64, 128, 256]
    found_icons = False
    
    for size in icon_sizes:
        icon_file = icons_dir / f"icon_{size}x{size}.png"
        if icon_file.exists():
            pixmap = QPixmap(str(icon_file))
            if not pixmap.isNull():
                icon.addPixmap(pixmap)
                found_icons = True
    
    # If specific icons not found, use logo.png and create sizes from it
    if not found_icons and logo_path.exists():
        try:
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                # Add the original size
                icon.addPixmap(pixmap)
                # Create scaled versions for different contexts
                for size in icon_sizes:
                    scaled = pixmap.scaled(size, size, aspectRatioMode=1, transformMode=1)  # KeepAspectRatio, SmoothTransformation
                    icon.addPixmap(scaled)
                logger.info(f"Loaded application icon from {logo_path}")
            else:
                logger.warning(f"Failed to load pixmap from {logo_path}")
        except Exception as e:
            logger.warning(f"Error loading icon from {logo_path}: {e}")
    elif not logo_path.exists():
        logger.warning(f"Logo file not found at {logo_path}. Application will use default icon.")
    
    return icon
