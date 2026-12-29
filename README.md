# meditations

Personal player and podcast feed for the free guided meditations from
[Home Base with Jeff Warren](https://www.homebasewithjeff.com). Audio streams from
Substack; nothing is rehosted here, and paid posts are left out.

https://mrgodot.github.io/meditations/

- `index.html`: plays a random meditation, with length and favorites filters
  (favorites and skips are saved in the browser on each device)
- `feed.xml`: podcast feed, also the page's data source
- `build_feed.py`: rebuilds the feed from the archive (`pip install requests`, then `python build_feed.py`)
- `.github/workflows/site.yml`: refreshes the feed every Friday and publishes to GitHub Pages
