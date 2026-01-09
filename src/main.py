import sys
import os
import logging
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from src.gui.main_window import MainWindow
from src.utils.icons import load_app_icon

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


def main():
    # Enable high DPI scaling (must be set before QApplication is created)
    from PyQt5.QtCore import QCoreApplication
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    # Create Qt application
    app = QApplication(sys.argv + ['-platform', 'windows:darkmode=2'])
    app.setApplicationName("Security Camera System")
    app.setOrganizationName("SecuritySystem")
    
    # Set application icon
    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    
    # Create and show main window
    window = MainWindow()
    window.show()
    
    logger.info("Security Camera System started")
    
    # Run application event loop
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

