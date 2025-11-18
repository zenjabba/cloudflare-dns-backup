"""Configuration management for Cloudflare DNS Backup."""
import os
from typing import List, Optional
from dotenv import load_dotenv

# Load environment variables from .env file if present
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    def __init__(self):
        """Initialize configuration from environment variables."""
        self.api_token = self._get_required("CLOUDFLARE_API_TOKEN")
        self.backup_schedule = os.getenv("BACKUP_SCHEDULE", "0 2 * * *")
        self.backup_zones = self._parse_zones(os.getenv("BACKUP_ZONES", "all"))
        self.backup_path = os.getenv("BACKUP_PATH", "/backups")

    def _get_required(self, key: str) -> str:
        """Get a required environment variable or raise an error."""
        value = os.getenv(key)
        if not value:
            raise ValueError(
                f"Required environment variable {key} is not set. "
                f"Please set it in your .env file or environment."
            )
        return value

    def _parse_zones(self, zones_str: str) -> Optional[List[str]]:
        """Parse the BACKUP_ZONES configuration.

        Args:
            zones_str: Comma-separated domain names or "all"

        Returns:
            None if "all" zones should be backed up, otherwise a list of domains
        """
        zones_str = zones_str.strip().lower()

        if zones_str == "all":
            return None

        # Parse comma-separated domains
        zones = [zone.strip() for zone in zones_str.split(",") if zone.strip()]

        if not zones:
            return None

        return zones

    @property
    def backup_all_zones(self) -> bool:
        """Check if all zones should be backed up."""
        return self.backup_zones is None

    def __repr__(self) -> str:
        """String representation hiding sensitive data."""
        return (
            f"Config(api_token='***', "
            f"backup_schedule='{self.backup_schedule}', "
            f"backup_zones={self.backup_zones}, "
            f"backup_path='{self.backup_path}')"
        )


def get_config() -> Config:
    """Get application configuration.

    Returns:
        Config instance

    Raises:
        ValueError: If required configuration is missing
    """
    return Config()
