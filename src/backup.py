"""Core backup functionality for Cloudflare DNS zones."""
import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

from cloudflare import Cloudflare
from cloudflare.types.zones import Zone

from .config import Config

logger = logging.getLogger(__name__)

# Retention period in days
RETENTION_DAYS = 14


class CloudflareBackup:
    """Handle Cloudflare DNS zone backups."""

    def __init__(self, config: Config):
        """Initialize the backup client.

        Args:
            config: Application configuration
        """
        self.config = config
        self.client = Cloudflare(api_token=config.api_token)
        self.backup_path = Path(config.backup_path)

    def get_zones(self) -> List[Zone]:
        """Get list of zones to backup based on configuration.

        Returns:
            List of Zone objects

        Raises:
            Exception: If unable to fetch zones from Cloudflare API
        """
        try:
            logger.info("Fetching zones from Cloudflare...")
            all_zones = list(self.client.zones.list())
            logger.info(f"Found {len(all_zones)} total zones in account")

            # Filter zones if specific domains are configured
            if not self.config.backup_all_zones:
                filtered_zones = [
                    zone
                    for zone in all_zones
                    if zone.name in self.config.backup_zones
                ]

                # Log any configured zones that weren't found
                found_names = {zone.name for zone in filtered_zones}
                missing = set(self.config.backup_zones) - found_names
                if missing:
                    logger.warning(
                        f"Configured zones not found in account: {', '.join(missing)}"
                    )

                logger.info(
                    f"Filtered to {len(filtered_zones)} zones based on configuration"
                )
                return filtered_zones

            return all_zones

        except Exception as e:
            logger.error(f"Failed to fetch zones: {e}")
            raise

    def export_zone(self, zone: Zone) -> str:
        """Export DNS records for a zone in BIND format.

        Args:
            zone: Zone object to export

        Returns:
            BIND format zone file content as string

        Raises:
            Exception: If unable to export zone
        """
        try:
            logger.info(f"Exporting zone: {zone.name} (ID: {zone.id})")

            # The export endpoint returns plain text BIND format
            # We need to use the raw HTTP client for this
            response = self.client.get(
                f"/zones/{zone.id}/dns_records/export",
                cast_to=str,
            )

            logger.info(f"Successfully exported {zone.name}")
            return response

        except Exception as e:
            logger.error(f"Failed to export zone {zone.name}: {e}")
            raise

    def save_backup(self, zone_name: str, content: str) -> Path:
        """Save backup content to a file and manage retention.

        Args:
            zone_name: Name of the zone (domain)
            content: BIND format zone file content

        Returns:
            Path to the saved backup file

        Raises:
            Exception: If unable to save backup
        """
        try:
            # Create zone-specific directory
            zone_dir = self.backup_path / zone_name
            zone_dir.mkdir(parents=True, exist_ok=True)

            # Create backup subdirectory
            backup_subdir = zone_dir / "backup"
            backup_subdir.mkdir(exist_ok=True)

            # Move existing current backup to backup subdirectory
            self._rotate_backups(zone_dir, backup_subdir)

            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}.zone"
            filepath = zone_dir / filename

            # Write new backup file
            filepath.write_text(content, encoding="utf-8")
            logger.info(f"Saved backup to {filepath}")

            # Clean up old backups
            self._cleanup_old_backups(backup_subdir)

            return filepath

        except Exception as e:
            logger.error(f"Failed to save backup for {zone_name}: {e}")
            raise

    def _rotate_backups(self, zone_dir: Path, backup_subdir: Path) -> None:
        """Move existing backup files to the backup subdirectory.

        Args:
            zone_dir: Main zone directory
            backup_subdir: Backup subdirectory
        """
        try:
            # Find all .zone files in the main directory (not in subdirectories)
            zone_files = sorted(
                [f for f in zone_dir.glob("*.zone") if f.is_file()],
                key=lambda x: x.stat().st_mtime,
                reverse=True
            )

            # Move all existing backups to the backup subdirectory
            for zone_file in zone_files:
                dest = backup_subdir / zone_file.name
                shutil.move(str(zone_file), str(dest))
                logger.debug(f"Rotated {zone_file.name} to backup subdirectory")

        except Exception as e:
            logger.warning(f"Failed to rotate backups: {e}")

    def _cleanup_old_backups(self, backup_dir: Path) -> None:
        """Remove backups older than the retention period.

        Args:
            backup_dir: Directory containing old backups
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=RETENTION_DAYS)
            deleted_count = 0

            for backup_file in backup_dir.glob("*.zone"):
                # Get file modification time
                file_mtime = datetime.fromtimestamp(backup_file.stat().st_mtime)

                if file_mtime < cutoff_date:
                    backup_file.unlink()
                    deleted_count += 1
                    logger.debug(f"Deleted old backup: {backup_file.name}")

            if deleted_count > 0:
                logger.info(
                    f"Cleaned up {deleted_count} backup(s) older than {RETENTION_DAYS} days"
                )

        except Exception as e:
            logger.warning(f"Failed to cleanup old backups: {e}")

    def backup_zone(self, zone: Zone) -> Optional[Path]:
        """Backup a single zone.

        Args:
            zone: Zone to backup

        Returns:
            Path to backup file if successful, None otherwise
        """
        try:
            content = self.export_zone(zone)
            filepath = self.save_backup(zone.name, content)
            return filepath
        except Exception as e:
            logger.error(f"Failed to backup zone {zone.name}: {e}")
            return None

    def backup_all(self) -> dict:
        """Backup all configured zones.

        Returns:
            Dictionary with backup results:
            {
                'total': int,
                'successful': int,
                'failed': int,
                'backups': List[Path]
            }
        """
        logger.info("Starting backup process...")
        logger.info(f"Backup configuration: {self.config}")

        results = {
            "total": 0,
            "successful": 0,
            "failed": 0,
            "backups": [],
        }

        try:
            zones = self.get_zones()
            results["total"] = len(zones)

            if not zones:
                logger.warning("No zones found to backup")
                return results

            logger.info(f"Backing up {len(zones)} zones...")

            for zone in zones:
                filepath = self.backup_zone(zone)
                if filepath:
                    results["successful"] += 1
                    results["backups"].append(filepath)
                else:
                    results["failed"] += 1

            logger.info(
                f"Backup complete: {results['successful']}/{results['total']} successful, "
                f"{results['failed']} failed"
            )

        except Exception as e:
            logger.error(f"Backup process failed: {e}")
            raise

        return results
