"""Pull website content from Google Drive into the Jekyll site.

Reads:
  - the "MonashNLP website data" Google Sheet (tabs People, Publications, News)
  - the About and Vacancies Google Docs
  - profile / publication images linked from the Sheet (Google Drive links)

Writes (only when the content actually changed):
  _data/people.yml, _data/publist.yml, _data/news.yml
  _includes/synced/about.md, _includes/synced/vacancies.md
  images/teampic/synced/*.jpg, images/pubpic/synced/*.jpg

Auth: a Google service account whose JSON key is in the env var
GOOGLE_SERVICE_ACCOUNT_JSON. Share the Sheet, the two Docs and the photo
folder with the service account's email (Viewer is enough).

For local testing without Google: --from-dir DIR reads sheet.json,
about.md, vacancies.md and images/<drive-file-id> from DIR instead.
"""

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
CONFIG = yaml.safe_load((ROOT / "scripts" / "google_sources.yml").read_text(encoding="utf-8"))
CACHE_FILE = ROOT / "scripts" / ".image_cache.json"

# Display order and grouping of roles on the Team page.
ROLE_GROUPS = [
    ("Staff", ["Professor", "Associate Professor", "Senior Lecturer", "Lecturer",
               "Research Fellow", "Postdoctoral Researcher", "Research Assistant"]),
    ("Students", ["PhD Student", "Master Student"]),
    ("Visitors", ["Visiting Researcher"]),
    ("Alumni", ["Alumni"]),
]
# What people may type vs. what the site shows.
ROLE_ALIASES = {
    "phd": "PhD Student", "phd student": "PhD Student", "phd candidate": "PhD Student",
    "master": "Master Student", "masters": "Master Student", "master student": "Master Student",
    "masters student": "Master Student", "master's student": "Master Student",
    "postdoc": "Postdoctoral Researcher", "alumnus": "Alumni", "alumna": "Alumni",
}


def log(msg):
    print(msg, file=sys.stderr)


# --------------------------------------------------------------------------
# Sources: Google APIs, or a local directory for testing
# --------------------------------------------------------------------------
class GoogleSource:
    def __init__(self, key_json):
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession

        creds = service_account.Credentials.from_service_account_info(
            json.loads(key_json),
            scopes=["https://www.googleapis.com/auth/drive.readonly",
                    "https://www.googleapis.com/auth/spreadsheets.readonly"])
        self.s = AuthorizedSession(creds)

    def _get(self, url, **params):
        r = self.s.get(url, params=params, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"GET {url} -> {r.status_code}: {r.text[:300]}")
        return r

    def sheet_tabs(self, sheet_id, tabs):
        r = self._get(f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values:batchGet",
                      ranges=tabs, valueRenderOption="FORMATTED_VALUE")
        return {tab: vr.get("values", []) for tab, vr in zip(tabs, r.json()["valueRanges"])}

    def doc_markdown(self, doc_id):
        r = self._get(f"https://www.googleapis.com/drive/v3/files/{doc_id}/export",
                      mimeType="text/markdown")
        return r.content.decode("utf-8")

    def file_checksum(self, file_id):
        r = self._get(f"https://www.googleapis.com/drive/v3/files/{file_id}",
                      fields="md5Checksum,mimeType,modifiedTime", supportsAllDrives="true")
        j = r.json()
        return j.get("md5Checksum") or j.get("modifiedTime")

    def file_bytes(self, file_id):
        return self._get(f"https://www.googleapis.com/drive/v3/files/{file_id}",
                         alt="media", supportsAllDrives="true").content


class LocalSource:
    def __init__(self, d):
        self.d = Path(d)

    def sheet_tabs(self, sheet_id, tabs):
        data = json.loads((self.d / "sheet.json").read_text(encoding="utf-8"))
        return {t: data.get(t, []) for t in tabs}

    def doc_markdown(self, doc_id):
        name = "about.md" if doc_id == CONFIG["about_doc_id"] else "vacancies.md"
        return (self.d / name).read_text(encoding="utf-8")

    def file_checksum(self, file_id):
        return hashlib.md5(self.file_bytes(file_id)).hexdigest()

    def file_bytes(self, file_id):
        p = self.d / "images" / file_id
        if not p.exists():
            raise RuntimeError(f"no local image for {file_id}")
        return p.read_bytes()


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def rows_to_dicts(values, required):
    """First row is the header. Columns are matched by the start of their header
    text, case-insensitively, so 'Photo (Drive link)' matches key 'photo'."""
    if not values:
        raise RuntimeError("tab is empty (no header row)")
    header = [h.strip().lower() for h in values[0]]

    def col(key):
        for i, h in enumerate(header):
            if h.startswith(key):
                return i
        return None

    cols = {k: col(k) for k in required}
    missing = [k for k, v in cols.items() if v is None]
    if missing:
        raise RuntimeError(f"missing columns {missing}; header is {values[0]}")
    out = []
    for row in values[1:]:
        d = {k: (row[i].strip() if i < len(row) and row[i] else "") for k, i in cols.items()}
        if any(d.values()):
            out.append(d)
    return out


def visible(d):
    return d.get("show on website", "").strip().lower() not in ("no", "n", "false", "hide")


def yes(v):
    return v.strip().lower() in ("yes", "y", "true", "1", "x")


def drive_id(link):
    if not link:
        return None
    for pat in (r"/d/([A-Za-z0-9_-]{20,})", r"[?&]id=([A-Za-z0-9_-]{20,})"):
        m = re.search(pat, link)
        if m:
            return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{20,}", link):
        return link
    return None


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "item"


def norm_role(role):
    r = role.strip()
    return ROLE_ALIASES.get(r.lower(), r)


def parse_date(s):
    for fmt in ("%d %B %Y", "%d %b %Y", "%d. %B %Y", "%Y-%m-%d", "%d/%m/%Y", "%B %d, %Y", "%B %Y", "%b %Y"):
        try:
            return dt.datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    return None


def write_if_changed(path, content, changed):
    path = Path(path)
    data = content.encode("utf-8") if isinstance(content, str) else content
    if path.exists() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    changed.append(str(path.relative_to(ROOT)))


def dump_yaml(obj):
    head = "# Generated by scripts/sync_google.py from the Google Sheet. Edit the Sheet, not this file.\n"
    return head + yaml.safe_dump(obj, allow_unicode=True, sort_keys=False, width=1000)


# --------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------
class Images:
    def __init__(self, src):
        self.src = src
        self.cache = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}

    def fetch(self, link, folder, name, max_px, changed, label):
        """Download a Drive image, resize, save as JPEG. Returns site-relative path or ''."""
        fid = drive_id(link)
        if not fid:
            if link:
                log(f"WARNING {label}: not a Google Drive link: {link}")
            return ""
        rel = f"{folder}/{name}.jpg"
        out = ROOT / rel
        try:
            checksum = self.src.file_checksum(fid)
            key = f"{rel}|{fid}"
            if self.cache.get(key) == checksum and out.exists():
                return rel
            img = Image.open(io.BytesIO(self.src.file_bytes(fid)))
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, "white")
                bg.paste(img, mask=img.split()[-1])
                img = bg
            img = img.convert("RGB")
            img.thumbnail((max_px, max_px), Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=85, optimize=True)
            write_if_changed(out, buf.getvalue(), changed)
            self.cache = {k: v for k, v in self.cache.items() if not k.startswith(rel + "|")}
            self.cache[key] = checksum
            return rel
        except Exception as e:  # one bad photo must not break the whole site
            log(f"WARNING {label}: could not fetch image {link}: {e}")
            return rel if out.exists() else ""

    def finish(self, referenced, changed):
        """Delete synced images nobody links to any more; save the cache."""
        for folder in ("images/teampic/synced", "images/pubpic/synced"):
            d = ROOT / folder
            if not d.exists():
                continue
            for f in d.iterdir():
                rel = f"{folder}/{f.name}"
                if f.is_file() and rel not in referenced:
                    f.unlink()
                    changed.append(rel + " (removed)")
        self.cache = {k: v for k, v in self.cache.items() if k.split("|")[0] in referenced}
        write_if_changed(CACHE_FILE, json.dumps(self.cache, indent=1, sort_keys=True) + "\n", changed)


# --------------------------------------------------------------------------
# Content builders
# --------------------------------------------------------------------------
def build_people(rows, images, changed):
    order = [r for _, roles in ROLE_GROUPS for r in roles]
    people = []
    seen = {}
    for d in rows:
        if not d["name"] or not visible(d):
            continue
        role = norm_role(d["role"])
        group = next((g for g, roles in ROLE_GROUPS if role in roles), "Staff")
        base = slug(d["name"])
        seen[base] = seen.get(base, 0) + 1
        name_slug = base if seen[base] == 1 else f"{base}-{seen[base]}"
        photo = images.fetch(d["photo"], "images/teampic/synced", name_slug, 400, changed, d["name"])
        people.append({
            "name": d["name"],
            "role": role,
            "group": group,
            "homepage": d["homepage"],
            "topics": d["research topics"],
            "photo": photo,
            "_order": order.index(role) if role in order else len(order),
        })
    people.sort(key=lambda p: p["_order"])  # stable: keeps sheet order within a role
    for p in people:
        del p["_order"]
    return people


def build_publications(rows, images, changed):
    pubs = []
    for d in rows:
        if not d["title"] or not visible(d):
            continue
        highlight = yes(d["highlight"])
        image = ""
        if highlight and d["image"]:
            image = images.fetch(d["image"], "images/pubpic/synced", slug(d["title"]), 600, changed, d["title"])
        year = re.sub(r"\.0$", "", d["year"])
        pubs.append({
            "title": d["title"],
            "authors": d["authors"],
            "venue": d["venue"],
            "year": year,
            "url": d["paper link"],
            "highlight": highlight,
            "image": image,
            "description": d["description"],
        })
    pubs.sort(key=lambda p: -int(p["year"]) if p["year"].isdigit() else 0)
    return pubs


def build_news(rows):
    items = []
    for i, d in enumerate(rows):
        if not d["headline"] or not visible(d):
            continue
        when = parse_date(d["date"])
        items.append((when, i, {
            "date": f"{when.day} {when:%B %Y}" if when else d["date"],
            "headline": d["headline"],
        }))
    items.sort(key=lambda t: (t[0] is None, -(t[0].toordinal() if t[0] else 0), t[1]))
    return [it for _, _, it in items]


def clean_doc_markdown(md):
    """Tidy Google Docs' Markdown export for kramdown and protect it from Liquid."""
    lines = []
    for line in md.replace("\r\n", "\n").split("\n"):
        # Docs exports indented lists as block quotes ("> * item"); unwrap them.
        m = re.match(r"^((?:> ?)+)(\s*(?:[*+-]|\d+\.)\s.*)$", line)
        if m:
            line = m.group(2)
        # Docs uses trailing double-space line breaks between paragraphs.
        if line.endswith("  ") and not re.match(r"^\s*(?:[*+-]|\d+\.)\s", line):
            lines.append(line.rstrip())
            lines.append("")
            continue
        lines.append(line.rstrip())
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"
    head = "<!-- Generated by scripts/sync_google.py from a Google Doc. Edit the Doc, not this file. -->\n"
    return head + "{% raw %}\n" + text + "{% endraw %}\n"


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", help="read fixtures from a local directory instead of Google")
    args = ap.parse_args()

    if args.from_dir:
        src = LocalSource(args.from_dir)
    else:
        key = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
        if not key:
            log("GOOGLE_SERVICE_ACCOUNT_JSON is not set; nothing to sync.")
            return 0
        src = GoogleSource(key)

    # Fetch everything first; if any source fails we stop before touching the site.
    tabs = src.sheet_tabs(CONFIG["sheet_id"], ["People", "Publications", "News"])
    people_rows = rows_to_dicts(tabs["People"], ["name", "role", "homepage", "photo", "research topics", "show on website"])
    pub_rows = rows_to_dicts(tabs["Publications"], ["title", "authors", "venue", "year", "paper link", "highlight", "image", "description", "show on website"])
    news_rows = rows_to_dicts(tabs["News"], ["date", "headline", "show on website"])
    about = src.doc_markdown(CONFIG["about_doc_id"])
    vacancies = src.doc_markdown(CONFIG["vacancies_doc_id"])

    changed = []
    images = Images(src)
    people = build_people(people_rows, images, changed)
    pubs = build_publications(pub_rows, images, changed)
    news = build_news(news_rows)
    referenced = {p["photo"] for p in people if p["photo"]} | {p["image"] for p in pubs if p["image"]}
    images.finish(referenced, changed)

    write_if_changed(ROOT / "_data" / "people.yml", dump_yaml(people), changed)
    write_if_changed(ROOT / "_data" / "publist.yml", dump_yaml(pubs), changed)
    write_if_changed(ROOT / "_data" / "news.yml", dump_yaml(news), changed)
    write_if_changed(ROOT / "_includes" / "synced" / "about.md", clean_doc_markdown(about), changed)
    write_if_changed(ROOT / "_includes" / "synced" / "vacancies.md", clean_doc_markdown(vacancies), changed)

    log(f"{len(people)} people, {len(pubs)} publications, {len(news)} news items.")
    log("Changed: " + (", ".join(changed) if changed else "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
