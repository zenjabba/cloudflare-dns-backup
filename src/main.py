"""Main entry point for Cloudflare DNS Backup with scheduling."""
import logging
import sys
import time
from datetime import datetime

import schedule

from .backup import CloudflareBackup
from .config import get_config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger(__name__)


def parse_cron_schedule(cron_str: str) -> dict:
    """Parse cron-like schedule string into schedule parameters.

    Args:
        cron_str: Cron format string (e.g., "0 2 * * *")

    Returns:
        Dictionary with scheduling parameters
    """
    parts = cron_str.split()
    if len(parts) != 5:
        logger.warning(f"Invalid cron format: {cron_str}, using default")
        parts = ["0", "2", "*", "*", "*"]

    minute, hour, day, month, weekday = parts

    return {
        "minute": minute,
        "hour": hour,
        "day": day,
        "month": month,
        "weekday": weekday,
    }


def run_backup():
    """Execute a backup run."""
    logger.info("=" * 60)
    logger.info(f"Starting scheduled backup at {datetime.now()}")
    logger.info("=" * 60)

    try:
        config = get_config()
        backup = CloudflareBackup(config)
        results = backup.backup_all()

        logger.info("=" * 60)
        logger.info("Backup Summary:")
        logger.info(f"  Total zones: {results['total']}")
        logger.info(f"  Successful: {results['successful']}")
        logger.info(f"  Failed: {results['failed']}")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Backup run failed: {e}", exc_info=True)


def setup_schedule(schedule_str: str):
    """Setup the backup schedule.

    Args:
        schedule_str: Cron-like schedule string
    """
    params = parse_cron_schedule(schedule_str)

    # Parse schedule and setup
    # For simplicity, we'll support daily schedules at a specific time
    if params["hour"] != "*" and params["minute"] != "*":
        time_str = f"{params['hour'].zfill(2)}:{params['minute'].zfill(2)}"
        logger.info(f"Scheduling daily backup at {time_str}")
        schedule.every().day.at(time_str).do(run_backup)
    else:
        # Fallback to daily at 2 AM if parsing fails
        logger.warning("Could not parse schedule, defaulting to 02:00 daily")
        schedule.every().day.at("02:00").do(run_backup)


def run_once():
    """Run backup once and exit."""
    logger.info("Running one-time backup...")
    run_backup()
    logger.info("One-time backup complete. Exiting.")


def run_scheduler():
    """Run the scheduler continuously."""
    try:
        config = get_config()
        logger.info("Starting Cloudflare DNS Backup Scheduler")
        logger.info(f"Configuration: {config}")

        # Setup schedule
        setup_schedule(config.backup_schedule)

        # Show next scheduled run
        next_run = schedule.next_run()
        if next_run:
            logger.info(f"Next backup scheduled for: {next_run}")
        else:
            logger.warning("No backup scheduled!")

        # Run immediately on startup
        logger.info("Running initial backup on startup...")
        run_backup()

        # Keep running scheduled jobs
        logger.info("Scheduler is now running. Press Ctrl+C to exit.")
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute

    except KeyboardInterrupt:
        logger.info("Received shutdown signal. Exiting gracefully...")
    except Exception as e:
        logger.error(f"Scheduler failed: {e}", exc_info=True)
        sys.exit(1)


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Cloudflare DNS Backup - Automated DNS zone backup tool"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run backup once and exit (no scheduling)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0",
    )

    args = parser.parse_args()

    if args.once:
        run_once()
    else:
        run_scheduler()


if __name__ == "__main__":
    main()
