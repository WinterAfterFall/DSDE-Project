#!/usr/bin/env python3
"""
Script หลักสำหรับรัน Longdo Event Scraper และ export เป็น CSV

Usage:
    python run_scraper.py                    # Scrape 5 หน้า (default)
    python run_scraper.py --pages 1         # Scrape 10 หน้า
    python run_scraper.py --max-events 500 # Scrape 30,000 events
    python run_scraper.py --output events.csv # กำหนดชื่อไฟล์ output
"""

import argparse
import logging
import sys

from simple_longdo_scraper import SimpleLongdoScraper, export_to_csv


def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Longdo Event Scraper - ดึงข้อมูลอีเวนต์และส่งออกเป็น CSV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--pages",
        "-p",
        type=int,
        default=None,
        help="จำนวนหน้าที่ต้องการ scrape (ถ้าไม่ระบุจะใช้ --max-events แทน)",
    )

    parser.add_argument(
        "--max-events",
        "-m",
        type=int,
        default=None,
        help="จำนวน events สูงสุดที่ต้องการ (จะคำนวณจำนวนหน้าอัตโนมัติ)",
    )

    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="longdo_events.csv",
        help="ชื่อไฟล์ CSV output (default: longdo_events.csv)",
    )

    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="แสดง log แบบละเอียด",
    )

    parser.add_argument(
        "--limit",
        "-l",
        type=int,
        default=100,
        help="จำนวน events ต่อหน้า (default: 100)",
    )

    parser.add_argument(
        "--enrich",
        "-e",
        action="store_true",
        help="ดึงข้อมูล latitude และ longitude (จะใช้เวลานานขึ้น)",
    )

    parser.add_argument(
        "--workers",
        "-w",
        type=int,
        default=10,
        help="จำนวน parallel workers สำหรับดึง coordinates (default: 10)",
    )

    args = parser.parse_args()
    setup_logging(args.verbose)

    logger = logging.getLogger("main")

    # คำนวณจำนวนหน้าจาก max_events ถ้าไม่ระบุ pages
    if args.max_events:
        max_pages = (args.max_events + args.limit - 1) // args.limit  # ปัดขึ้น
        logger.info(f"Target: {args.max_events} events (will scrape up to {max_pages} pages)")
    elif args.pages:
        max_pages = args.pages
        logger.info(f"Starting Longdo Event Scraper (pages={max_pages})")
    else:
        max_pages = 5  # default
        logger.info(f"Starting Longdo Event Scraper (pages={max_pages}, default)")

    scraper = SimpleLongdoScraper()
    events = []  # เก็บ events ที่ได้มาแล้ว
    
    try:
        events = scraper.scrape_all(max_pages=max_pages, limit=args.limit, max_events=args.max_events)

        if not events:
            logger.warning("No events found!")
            return 1

        logger.info(f"Scraped {len(events)} events total")

        # Enrich with coordinates ถ้าเปิดใช้งาน
        if args.enrich:
            try:
                logger.info(f"Enriching events with coordinates (workers={args.workers})...")
                events = scraper.enrich_with_coordinates(events, max_workers=args.workers)
                coords_count = sum(1 for e in events if e.get("lat") and e.get("long"))
                logger.info(f"Enriched: {coords_count}/{len(events)} events have coordinates")
            except KeyboardInterrupt:
                logger.warning("Enrichment interrupted by user, saving current progress...")
                # events ยังคงมีข้อมูลที่ scrape มาแล้ว แค่ยังไม่ enrich

        export_to_csv(events, args.output)
        logger.info(f"Successfully exported {len(events)} events to {args.output}")

        return 0

    except KeyboardInterrupt:
        logger.warning("Interrupted by user (Ctrl+C)")
        if events:
            logger.info(f"Saving {len(events)} events that were scraped so far...")
            try:
                export_to_csv(events, args.output)
                logger.info(f"Successfully saved {len(events)} events to {args.output}")
            except Exception as e:
                logger.error(f"Failed to save CSV: {e}")
        else:
            logger.warning("No events to save")
        return 1
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        if events:
            logger.info(f"Attempting to save {len(events)} events before exiting...")
            try:
                export_to_csv(events, args.output)
                logger.info(f"Saved {len(events)} events to {args.output}")
            except Exception as save_error:
                logger.error(f"Failed to save CSV: {save_error}")
        return 1
    finally:    
        scraper.close()


if __name__ == "__main__":
    sys.exit(main())

