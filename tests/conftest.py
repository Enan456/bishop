"""
Bishop Test Configuration

Pytest fixtures and configuration for the test suite.
"""

import asyncio
import os
from pathlib import Path
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Set test environment variables before importing bishop modules
os.environ["BISHOP_SECRET_KEY"] = "test-secret-key-minimum-32-characters-here"
os.environ["BISHOP_DEBUG"] = "true"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_workspace(tmp_path: Path) -> Path:
    """Create a temporary workspace directory."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    return workspace


@pytest.fixture
def mock_beads_dir(temp_workspace: Path) -> Path:
    """Create a mock .beads directory."""
    beads_dir = temp_workspace / ".beads"
    beads_dir.mkdir()
    # Create empty issues.jsonl
    (beads_dir / "issues.jsonl").touch()
    return beads_dir


@pytest.fixture
def sample_work_item_data() -> dict:
    """Sample work item data for testing."""
    return {
        "id": "bd-a1b2",
        "title": "Implement user authentication",
        "description": "Add login and registration functionality",
        "type": "epic",
        "status": "open",
        "priority": 1,
        "labels": ["auth", "security"],
        "assignee": "developer",
    }


@pytest.fixture
def sample_story_data() -> dict:
    """Sample story data for testing."""
    return {
        "id": "bd-a1b2.1",
        "title": "Create login form",
        "description": "Build the login form component",
        "type": "task",
        "status": "in-progress",
        "priority": 2,
        "labels": ["story", "role:developer"],
        "parent": "bd-a1b2",
    }


@pytest.fixture
def mock_beads_cli():
    """Mock BeadsCLI for testing without actual Beads installation."""
    with patch("bishop.adapters.beads.cli_wrapper.BeadsCLI") as mock_cls:
        mock_instance = AsyncMock()
        mock_cls.return_value = mock_instance

        # Configure default mock responses
        mock_instance.is_initialized = AsyncMock(return_value=True)
        mock_instance.version = AsyncMock(return_value="1.0.0")
        mock_instance.init = AsyncMock(return_value={"status": "initialized"})
        mock_instance.list = AsyncMock(return_value=[])
        mock_instance.ready = AsyncMock(return_value=[])
        mock_instance.stats = AsyncMock(
            return_value={
                "total": 0,
                "open": 0,
                "closed": 0,
            }
        )

        yield mock_instance


@pytest.fixture
def mock_settings():
    """Mock settings for testing."""
    with patch("bishop.config.settings") as mock:
        mock.debug = True
        mock.secret_key = MagicMock()
        mock.secret_key.get_secret_value.return_value = "test-secret-key-32-chars-minimum"
        mock.host = "127.0.0.1"
        mock.port = 8000
        mock.beads_path = Path("/usr/local/bin/bd")
        mock.beads_actor = "test"
        mock.beads_no_auto_flush = False
        mock.log_level = "DEBUG"
        mock.is_github_configured = False
        mock.is_jira_configured = False
        mock.is_azure_devops_configured = False
        yield mock
