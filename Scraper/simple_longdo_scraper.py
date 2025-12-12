#!/usr/bin/env python3
"""
Simple Longdo Event Scraper
ดึงข้อมูลอีเวนต์จาก https://event.longdo.com/th/event และส่งออกเป็น CSV
"""

import csv
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup


class SimpleLongdoScraper:

        def __init__(self):
            """Initialize scraper"""
            self.base_url = "https://event.longdo.com/th/searchevent"
            self.event_detail_url = "https://event.longdo.com/th/event"
            self.default_limit = 100
            self.session = requests.Session()
            self.session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            self.logger = logging.getLogger(__name__)
            self._last_request_time = 0
            self._rate_limit_delay = 1.0

        def _rate_limit(self):

            elapsed = time.time() - self._last_request_time
            if elapsed < self._rate_limit_delay:
                time.sleep(self._rate_limit_delay - elapsed)
            self._last_request_time = time.time()

        def fetch_page(self, url: str, retries: int = 3, timeout: int = 60) -> str:

            self._rate_limit()
            
            for attempt in range(retries + 1):
                try:
                    response = self.session.get(url, timeout=timeout)
                    response.raise_for_status()
                    return response.text
                except (requests.Timeout, requests.ConnectionError) as e:
                    if attempt < retries:
                        wait_time = (attempt + 1) * 5
                        self.logger.warning(
                            f"Timeout/Connection error on attempt {attempt + 1}/{retries + 1} "
                            f"for {url}, retrying in {wait_time}s..."
                        )
                        time.sleep(wait_time)
                    else:
                        self.logger.error(f"Failed to fetch {url} after {retries + 1} attempts: {e}")
                        raise
                except requests.RequestException as e:
                    self.logger.error(f"Error fetching {url}: {e}")
                    raise

        def parse_events(self, html: str) -> list[dict[str, Any]]:

            soup = BeautifulSoup(html, "html.parser")
            events = []

            event_holders = soup.find_all("div", class_="eventholder")
            self.logger.debug(f"Found {len(event_holders)} eventholder divs")

            if not event_holders:
                self.logger.debug("No eventholder found, checking for other patterns...")
                all_divs = soup.find_all("div")
                self.logger.debug(f"Total divs found: {len(all_divs)}")
                event_links = soup.find_all("a", class_="eventlink")
                self.logger.debug(f"Found {len(event_links)} eventlink elements")

            for holder in event_holders:
                event = self._parse_event_holder(holder)
                if event:
                    events.append(event)

            return events

        def _parse_event_holder(self, holder) -> dict[str, Any] | None:
            try:
                event_link = holder.find("a", class_="eventlink")
                if not event_link:
                    return None

                if "moretext" in event_link.get("class", []):
                    return None

                href = event_link.get("href", "")
                event_id = self._extract_event_id(href)
                if not event_id:
                    return None

                title_elem = event_link.find("span", class_="eventtitle")
                title = title_elem.get_text(strip=True) if title_elem else ""

                time_elem = event_link.find("span", class_="time")
                if not time_elem:
                    righttext = holder.find("div", class_="righttext")
                    if righttext:
                        time_elem = righttext.find("span", class_="time")
                time_str = time_elem.get_text(strip=True) if time_elem else ""

                description = self._extract_description(event_link)

                icon_elem = event_link.find("img", class_="icon")
                icon_url = icon_elem.get("src", "") if icon_elem else ""

                postby_elem = holder.find("span", class_="postby")
                posted_by = ""
                if postby_elem:
                    postby_link = postby_elem.find("a")
                    posted_by = postby_link.get_text(strip=True) if postby_link else ""

                avatar_elem = holder.find("img", class_="avatar")
                avatar_url = avatar_elem.get("src", "") if avatar_elem else ""

                count_elem = holder.find("span", class_="count")
                count_info = count_elem.get_text(strip=True) if count_elem else ""

                return {
                    "event_id": event_id,
                    "title": title,
                    "time": time_str,
                    "description": description,
                    "posted_by": posted_by,
                    "icon_url": icon_url,
                    "avatar_url": avatar_url,
                    "count_info": count_info,
                }

            except Exception as e:
                self.logger.warning(f"Failed to parse event holder: {e}")
                return None

        def _extract_event_id(self, href: str) -> str:
            match = re.search(r"showEvent\('([^']+)'\)", href)
            return match.group(1) if match else ""

        def _extract_description(self, event_link) -> str:

            full_text = event_link.get_text(separator="\n", strip=True)

            title_elem = event_link.find("span", class_="eventtitle")
            time_elem = event_link.find("span", class_="time")

            title = title_elem.get_text(strip=True) if title_elem else ""
            time_str = time_elem.get_text(strip=True) if time_elem else ""

            description = full_text
            if title:
                description = description.replace(title, "", 1)
            if time_str:
                description = description.replace(time_str, "", 1)

            description = "\n".join(
                line.strip() for line in description.split("\n") if line.strip()
            )

            return description

        def _build_url(self, offset: int = 0, limit: int | None = None) -> str:

            limit = limit or self.default_limit
            return f"{self.base_url}/*/{offset}/{limit}"

        def scrape_all(
            self, 
            max_pages: int = 10, 
            limit: int | None = None,
            max_events: int | None = None
        ) -> list[dict[str, Any]]:

            all_events = []
            scraped_at = int(time.time())
            limit = limit or self.default_limit

            try:
                for page in range(max_pages):
                    if max_events and len(all_events) >= max_events:
                        self.logger.info(f"Reached target of {max_events} events, stopping...")
                        break

                    offset = page * limit
                    remaining = max_events - len(all_events) if max_events else None
                    self.logger.info(
                        f"Scraping page {page + 1}/{max_pages} (offset={offset}, "
                        f"total={len(all_events)}/{max_events if max_events else '∞'})..."
                    )

                    try:
                        url = self._build_url(offset=offset, limit=limit)
                        self.logger.debug(f"Fetching URL: {url}")
                        
                        html = self.fetch_page(url, retries=3, timeout=60)
                        
                        if page == 0:
                            with open("debug_page1.html", "w", encoding="utf-8") as f:
                                f.write(html)
                            self.logger.debug("Saved first page HTML to debug_page1.html")
                        
                        events = self.parse_events(html)

                        if not events:
                            self.logger.info(f"No events found on page {page + 1}, stopping...")
                            break

                        for event in events:
                            event["scraped_at"] = scraped_at

                        all_events.extend(events)
                        self.logger.info(f"Page {page + 1}: found {len(events)} events (total: {len(all_events)})")

                        if max_events and len(all_events) >= max_events:
                            all_events = all_events[:max_events]
                            self.logger.info(f"Reached target of {max_events} events, stopping...")
                            break

                    except requests.RequestException as e:
                        self.logger.error(
                            f"Network error on page {page + 1} (offset={offset}): {e}. "
                            f"Skipping this page and continuing..."
                        )
                        time.sleep(5)
                        continue
                    except Exception as e:
                        self.logger.error(
                            f"Error scraping page {page + 1} (offset={offset}): {e}. "
                            f"Skipping this page and continuing..."
                        )
                        time.sleep(2)
                        continue

            except KeyboardInterrupt:
                self.logger.warning("Scraping interrupted by user (Ctrl+C)")
                self.logger.info(f"Collected {len(all_events)} events so far, returning them...")

            self.logger.info(f"Total events scraped: {len(all_events)}")
            return all_events

        def fetch_event_detail(self, event_id: str) -> str:

            url = f"{self.event_detail_url}/{event_id}"
            self._rate_limit()
            
            try:
                self.logger.debug(f"Fetching event detail: {url}")
                response = self.session.post(url, timeout=30)
                response.raise_for_status()
                return response.text
            except requests.RequestException as e:
                self.logger.warning(f"Error fetching event detail for {event_id}: {e}")
                raise

        def _extract_coordinates(self, html: str) -> tuple[float | None, float | None]:

            soup = BeautifulSoup(html, "html.parser")
            
            mapholder = soup.find("a", id="mapholder")
            if not mapholder:
                mapholder = soup.find("a", class_="mapholder")
            
            if not mapholder:
                return None, None
            
            style = mapholder.get("style", "")
            if not style:
                return None, None
            
            url_match = re.search(r"url\(['\"]?([^'\"]+)['\"]?\)", style)
            if not url_match:
                return None, None
            
            map_url = url_match.group(1)
            
            parsed = urlparse(map_url)
            params = parse_qs(parsed.query)
            
            lat = params.get("lat", [None])[0]
            long = params.get("long", [None])[0]
            
            try:
                lat = float(lat) if lat else None
                long = float(long) if long else None
            except (ValueError, TypeError):
                return None, None
            
            return lat, long

        def _fetch_coordinates_for_event(
            self, event_id: str
        ) -> tuple[str, float | None, float | None, str | None]:

            url = f"{self.event_detail_url}/{event_id}"
            
            try:

                for attempt in range(3):
                    try:
                        response = requests.post(url, timeout=60)
                        response.raise_for_status()
                        lat, long = self._extract_coordinates(response.text)
                        return event_id, lat, long, None
                    except (requests.Timeout, requests.ConnectionError) as e:
                        if attempt < 2:
                            time.sleep((attempt + 1) * 2)
                            continue
                        else:
                            return event_id, None, None, f"Timeout after 3 attempts: {str(e)}"
                
            except Exception as e:
                return event_id, None, None, str(e)

        def enrich_with_coordinates(
            self,
            events: list[dict[str, Any]],
            max_workers: int = 10,
            log_interval: int = 10,
        ) -> list[dict[str, Any]]:

            total = len(events)
            if total == 0:
                return events

            self.logger.info(f"Enriching {total} events with coordinates (max_workers={max_workers})")

            event_id_to_indices: dict[str, list[int]] = {}
            for idx, event in enumerate(events):
                event_id = event.get("event_id")
                if event_id:
                    if event_id not in event_id_to_indices:
                        event_id_to_indices[event_id] = []
                    event_id_to_indices[event_id].append(idx)

            unique_event_ids = list(event_id_to_indices.keys())
            total_unique = len(unique_event_ids)
            
            coordinates_map: dict[str, tuple[float | None, float | None]] = {}
            completed = 0
            failed_count = 0
            failed_events: list[tuple[str, str]] = []
            last_logged = 0

            try:
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    future_to_event_id = {
                        executor.submit(self._fetch_coordinates_for_event, event_id): event_id
                        for event_id in unique_event_ids
                    }

                    for future in as_completed(future_to_event_id):
                        try:
                            event_id, lat, long, error = future.result()
                            completed += 1
                            
                            coordinates_map[event_id] = (lat, long)
                            
                            if error:
                                failed_count += 1
                                failed_events.append((event_id, error))
                                self.logger.debug(f"Failed to fetch coordinates for {event_id}: {error}")
                            elif lat is None or long is None:
                                failed_count += 1
                                failed_events.append((event_id, "No coordinates found in HTML"))
                                self.logger.debug(f"No coordinates found for {event_id}")
                            
                            if completed - last_logged >= log_interval or completed == total_unique:
                                progress_pct = (completed / total_unique) * 100
                                self.logger.info(
                                    f"Progress: {completed}/{total_unique} ({progress_pct:.0f}%) - "
                                    f"{failed_count} failed"
                                )
                                last_logged = completed
                        except KeyboardInterrupt:
                            self.logger.warning("Enrichment interrupted by user, processing collected data...")
                            for f in future_to_event_id:
                                f.cancel()
                            break
            except KeyboardInterrupt:
                self.logger.warning("Enrichment interrupted by user, saving progress...")

            for event in events:
                event_id = event.get("event_id")
                if event_id and event_id in coordinates_map:
                    lat, long = coordinates_map[event_id]
                    event["lat"] = lat
                    event["long"] = long
                else:
                    event["lat"] = None
                    event["long"] = None

            coords_count = sum(1 for e in events if e.get("lat") and e.get("long"))
            self.logger.info(f"Enrichment complete: {coords_count}/{total} events have coordinates")
            
            if failed_events:
                self.logger.warning(f"Failed to get coordinates for {len(failed_events)} events:")
                for event_id, error in failed_events[:10]:
                    self.logger.warning(f"  - {event_id}: {error}")
                if len(failed_events) > 10:
                    self.logger.warning(f"  ... and {len(failed_events) - 10} more")

            return events

        def close(self):
            self.session.close()


def export_to_csv(events: list[dict[str, Any]], filename: str = "longdo_events.csv"):
    if not events:
        logging.warning("No events to export")
        return

    fieldnames = list(events[0].keys())

    with open(filename, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(events)

    logging.info(f"Exported {len(events)} events to {filename}")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    scraper = SimpleLongdoScraper()
    try:
        events = scraper.scrape_all(max_pages=5)
        export_to_csv(events, "longdo_events.csv")
    finally:
        scraper.close()