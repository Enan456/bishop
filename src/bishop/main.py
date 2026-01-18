"""
Bishop Application Entry Point

Main entry point for running the Bishop application.
"""

import logging
import sys

from nicegui import app, ui

from bishop.config import settings
from bishop.ui.app import BishopApp


def setup_logging():
    """Configure application logging."""
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )


def main():
    """Run the Bishop application."""
    setup_logging()
    logger = logging.getLogger(__name__)

    logger.info("Starting Bishop - Project Management Integration Hub")
    logger.info(f"Debug mode: {settings.debug}")
    logger.info(f"Server: {settings.host}:{settings.port}")

    # Create main page
    @ui.page("/")
    def index():
        bishop_app = BishopApp()
        bishop_app.build()

    # Health check endpoint
    @app.get("/health")
    def health():
        return {"status": "healthy", "service": "bishop"}

    # Run the application
    ui.run(
        host=settings.host,
        port=settings.port,
        title="Bishop - Project Management Hub",
        favicon="🗿",  # Chess piece emoji as favicon
        reload=settings.debug,
        show=False,  # Don't auto-open browser
    )


if __name__ == "__main__":
    main()
