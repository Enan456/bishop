"""
Bishop Configuration Module

Centralized configuration management using Pydantic BaseSettings.
All settings are loaded from environment variables with optional .env file support.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Environment variables are prefixed with BISHOP_ for core settings.
    External service settings use their native prefixes (GITHUB_, JIRA_, etc).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # =========================================================================
    # Core Settings
    # =========================================================================

    debug: bool = Field(
        default=False,
        validation_alias="BISHOP_DEBUG",
        description="Enable debug mode",
    )

    secret_key: SecretStr = Field(
        validation_alias="BISHOP_SECRET_KEY",
        description="Secret key for session encryption (min 32 chars)",
    )

    host: str = Field(
        default="0.0.0.0",
        validation_alias="BISHOP_HOST",
        description="Server host",
    )

    port: int = Field(
        default=8000,
        validation_alias="BISHOP_PORT",
        ge=1,
        le=65535,
        description="Server port",
    )

    # =========================================================================
    # Claude Code Execution
    # =========================================================================

    anthropic_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="ANTHROPIC_API_KEY",
        description="Anthropic API key for Claude Code",
    )

    claude_docker_image: str = Field(
        default="bishop-claude:latest",
        validation_alias="BISHOP_CLAUDE_DOCKER_IMAGE",
        description="Docker image for Claude Code execution",
    )

    claude_timeout: int = Field(
        default=300,
        validation_alias="BISHOP_CLAUDE_TIMEOUT",
        ge=30,
        le=3600,
        description="Claude execution timeout in seconds",
    )

    claude_max_sessions: int = Field(
        default=5,
        validation_alias="BISHOP_CLAUDE_MAX_SESSIONS",
        ge=1,
        le=20,
        description="Maximum concurrent Claude sessions",
    )

    # =========================================================================
    # Beads Configuration
    # =========================================================================

    beads_path: Path = Field(
        default=Path("/usr/local/bin/bd"),
        validation_alias="BEADS_PATH",
        description="Path to Beads CLI executable",
    )

    beads_actor: str = Field(
        default="bishop",
        validation_alias="BEADS_ACTOR",
        description="Actor name for Beads audit trail",
    )

    beads_no_auto_flush: bool = Field(
        default=False,
        validation_alias="BEADS_NO_AUTO_FLUSH",
        description="Disable automatic JSONL sync",
    )

    # =========================================================================
    # GitHub Integration
    # =========================================================================

    github_token: SecretStr | None = Field(
        default=None,
        validation_alias="GITHUB_TOKEN",
        description="GitHub Personal Access Token",
    )

    github_app_id: str | None = Field(
        default=None,
        validation_alias="GITHUB_APP_ID",
        description="GitHub App ID",
    )

    github_app_private_key_path: Path | None = Field(
        default=None,
        validation_alias="GITHUB_APP_PRIVATE_KEY_PATH",
        description="Path to GitHub App private key file",
    )

    # =========================================================================
    # Jira Integration
    # =========================================================================

    jira_base_url: str | None = Field(
        default=None,
        validation_alias="JIRA_BASE_URL",
        description="Jira Cloud base URL",
    )

    jira_email: str | None = Field(
        default=None,
        validation_alias="JIRA_EMAIL",
        description="Jira account email",
    )

    jira_api_token: SecretStr | None = Field(
        default=None,
        validation_alias="JIRA_API_TOKEN",
        description="Jira API token",
    )

    # =========================================================================
    # Azure DevOps Integration
    # =========================================================================

    azure_devops_org_url: str | None = Field(
        default=None,
        validation_alias="AZURE_DEVOPS_ORG_URL",
        description="Azure DevOps organization URL",
    )

    azure_devops_pat: SecretStr | None = Field(
        default=None,
        validation_alias="AZURE_DEVOPS_PAT",
        description="Azure DevOps Personal Access Token",
    )

    # =========================================================================
    # CodeRabbit Integration (Automatic PR Reviews)
    # =========================================================================

    coderabbit_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="CODERABBIT_API_KEY",
        description="CodeRabbit API key for automatic PR reviews",
    )

    coderabbit_auto_review: bool = Field(
        default=True,
        validation_alias="CODERABBIT_AUTO_REVIEW",
        description="Automatically trigger reviews on PR creation",
    )

    # =========================================================================
    # Validators
    # =========================================================================

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: SecretStr) -> SecretStr:
        """Ensure secret key is at least 32 characters."""
        if len(v.get_secret_value()) < 32:
            raise ValueError("Secret key must be at least 32 characters")
        return v

    @field_validator("beads_path")
    @classmethod
    def validate_beads_path(cls, v: Path) -> Path:
        """Check if Beads CLI exists at the specified path."""
        # Don't fail if not found - might be in PATH
        if v.exists() and not v.is_file():
            raise ValueError(f"Beads path is not a file: {v}")
        return v

    # =========================================================================
    # Helper Properties
    # =========================================================================

    @property
    def is_github_configured(self) -> bool:
        """Check if GitHub integration is configured."""
        return self.github_token is not None or (
            self.github_app_id is not None and self.github_app_private_key_path is not None
        )

    @property
    def is_jira_configured(self) -> bool:
        """Check if Jira integration is configured."""
        return all([self.jira_base_url, self.jira_email, self.jira_api_token])

    @property
    def is_azure_devops_configured(self) -> bool:
        """Check if Azure DevOps integration is configured."""
        return all([self.azure_devops_org_url, self.azure_devops_pat])

    @property
    def is_coderabbit_configured(self) -> bool:
        """Check if CodeRabbit integration is configured."""
        return self.coderabbit_api_key is not None

    @property
    def log_level(self) -> Literal["DEBUG", "INFO", "WARNING", "ERROR"]:
        """Get log level based on debug setting."""
        return "DEBUG" if self.debug else "INFO"


@lru_cache
def get_settings() -> Settings:
    """
    Get cached application settings.

    Settings are cached to avoid re-reading .env file on every access.
    Call get_settings.cache_clear() to reload settings.

    Returns:
        Settings: Application settings instance
    """
    return Settings()


# Convenience alias
settings = get_settings()
