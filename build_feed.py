"""Build a personal podcast feed from the free audio posts in a Substack archive.

Usage: python build_feed.py [output_path]
Requires: requests
"""
from __future__ import annotations

import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any, Iterator

import requests

BASE_URL = "https://www.homebasewithjeff.com"
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"


@dataclass(frozen=True)
class Episode:
    """One free audio post."""

    title: str
    published: datetime
    duration_s: int
    audio_url: str
    page_url: str

    @classmethod
    def from_post(cls, post: dict[str, Any]) -> Episode:
        """Create an episode from a Substack archive post."""
        return cls(
            title=post["title"].strip(),
            published=datetime.fromisoformat(post["post_date"].replace("Z", "+00:00")),
            duration_s=round(post.get("podcast_duration") or 0),
            audio_url=post["podcast_url"],
            page_url=post["canonical_url"],
        )


class SubstackArchive:
    """Reads the public archive listing of a Substack publication."""

    def __init__(self, base_url: str, pause_s: float = 0.5) -> None:
        """Store the publication URL and the pause between requests."""
        self.base_url = base_url
        self.pause_s = pause_s

    def posts(self) -> Iterator[dict[str, Any]]:
        """Yield every post, newest first, following the cursor."""
        params: dict[str, Any] = {"sort": "new", "search": "", "limit": 12}
        while True:
            response = requests.get(
                url=f"{self.base_url}/api/v1/archive",
                params=params,
                headers={"User-Agent": "personal-feed-builder/1.0"},
                timeout=30,
            )
            response.raise_for_status()
            page = response.json()
            yield from page["posts"]
            cursor = page.get("nextCursor")
            if not cursor or not page["posts"] or cursor == params.get("cursor"):
                return
            params["cursor"] = cursor
            time.sleep(self.pause_s)

    def free_episodes(self) -> list[Episode]:
        """Return the audio posts that are open to everyone."""
        return [
            Episode.from_post(post=post)
            for post in self.posts()
            if post["type"] == "podcast"
            and post["audience"] == "everyone"
            and post.get("podcast_url")
        ]


class PodcastFeed:
    """Renders episodes as podcast RSS."""

    def __init__(self, title: str, link: str, episodes: list[Episode]) -> None:
        """Store the channel details and episodes."""
        self.title = title
        self.link = link
        self.episodes = episodes

    def write(self, path: Path) -> None:
        """Write the feed as XML."""
        ET.register_namespace("itunes", ITUNES)
        rss = ET.Element("rss", {"version": "2.0"})
        channel = ET.SubElement(rss, "channel")
        self._add(parent=channel, tag="title", text=self.title)
        self._add(parent=channel, tag="link", text=self.link)
        self._add(parent=channel, tag="description", text="Personal feed of the free guided meditations.")
        self._add(parent=channel, tag="language", text="en")
        self._add(parent=channel, tag=f"{{{ITUNES}}}author", text="Jeff Warren")
        self._add(parent=channel, tag=f"{{{ITUNES}}}block", text="Yes")  # keep out of directories
        for episode in self.episodes:
            self._add_item(channel=channel, episode=episode)
        tree = ET.ElementTree(rss)
        ET.indent(tree)
        tree.write(path, encoding="utf-8", xml_declaration=True)

    def _add_item(self, channel: ET.Element, episode: Episode) -> None:
        """Append one episode to the channel."""
        item = ET.SubElement(channel, "item")
        self._add(parent=item, tag="title", text=episode.title)
        self._add(parent=item, tag="link", text=episode.page_url)
        self._add(parent=item, tag="description", text=f"Original post: {episode.page_url}")
        guid = self._add(parent=item, tag="guid", text=episode.page_url)
        guid.set("isPermaLink", "true")
        published = episode.published.astimezone(tz=timezone.utc)
        self._add(parent=item, tag="pubDate", text=format_datetime(dt=published, usegmt=True))
        self._add(parent=item, tag=f"{{{ITUNES}}}duration", text=str(episode.duration_s))
        ET.SubElement(item, "enclosure", {"url": episode.audio_url, "length": "0", "type": "audio/mpeg"})

    @staticmethod
    def _add(parent: ET.Element, tag: str, text: str) -> ET.Element:
        """Append a text element and return it."""
        element = ET.SubElement(parent, tag)
        element.text = text
        return element


def main() -> None:
    """Fetch the archive and write the feed."""
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "feed.xml")
    episodes = SubstackArchive(base_url=BASE_URL).free_episodes()
    if not episodes:
        raise SystemExit("No episodes found; leaving the existing feed alone.")
    PodcastFeed(title="Home Base Meditations (personal)", link=BASE_URL, episodes=episodes).write(path=path)
    print(f"Wrote {len(episodes)} episodes to {path}")


if __name__ == "__main__":
    main()
