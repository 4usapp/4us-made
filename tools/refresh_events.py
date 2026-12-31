#!/usr/bin/env python3
"""Refresh the phone flyers on made.4us.co from the live Explore feed.

Read-only: it only reads https://explore.4us.co/api/public/events.
It rewrites the flyer slides in index.html between the live-events markers
and saves small copies of the flyers in img/live/. If the feed can't be read,
or has fewer than 3 upcoming events, the page is left as it is.
"""
import html, io, json, os, re, sys, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

FEED = "https://explore.4us.co/api/public/events"
BASE = "https://explore.4us.co"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "index.html")
IMG_DIR = os.path.join(ROOT, "img", "live")
LA = ZoneInfo("America/Los_Angeles")
MAX = 10
START, END = "<!-- live-events:start -->", "<!-- live-events:end -->"

ICON_SHARE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 10H4v11h16V10h-3m-5 5V3m-4 4 4-4 4 4"/></svg>'
ICON_SAVE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 5.5a5 5 0 0 0-7 0L12 7l-1.5-1.5a5 5 0 0 0-7 7L12 21l8.5-8.5a5 5 0 0 0 0-7Z"/></svg>'
ICON_EXPAND = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6"/></svg>'
ICON_NEXT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>'


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "4Us-made-site-refresh"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def when(start):
    t = start.astimezone(LA)
    return t.strftime("%a, %b ") + str(t.day) + " · " + t.strftime("%I:%M %p").lstrip("0") + " " + t.tzname()


def save_flyer(ev):
    art = (ev.get("guestArtwork") or {}).get("url") or (ev.get("artwork") or {}).get("url")
    if not art:
        return None
    name = re.sub(r"[^A-Za-z0-9_-]", "", ev["id"]) + "-" + str(ev.get("revision", 1)) + ".webp"
    path = os.path.join(IMG_DIR, name)
    if not os.path.exists(path):
        from PIL import Image
        raw = get(art if art.startswith("http") else BASE + art)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((640, 1000))
        im.save(path, "WEBP", quality=80)
    return "/img/live/" + name


def slide(ev, img, featured):
    if not re.fullmatch(r"evt_[a-zA-Z0-9_-]+", ev["id"]): raise ValueError("Invalid event ID")
    event_id = ev["id"]
    t = html.escape(ev["title"].strip())
    w = html.escape(when(ev["_start"]))
    return f'''          <article class="phone-slide"{" data-featured" if featured else ""}>
            <div class="phone-card">
              <a class="flyer-link" href="https://explore.4us.co/events/{event_id}" aria-label="{t}. Explore events">
                <img src="{img}" alt="{t} flyer" draggable="false" loading="lazy" decoding="async">
              </a>
              <div class="flyer-actions" role="group" aria-label="Flyer actions">
                <a href="https://explore.4us.co/events/{event_id}" aria-label="Share · Open Explore">{ICON_SHARE}</a>
                <a href="https://explore.4us.co/events/{event_id}" aria-label="Save · Open Explore">{ICON_SAVE}</a>
                <a href="https://explore.4us.co/events/{event_id}" aria-label="Expand · Open Explore">{ICON_EXPAND}</a>
              </div>
            </div>
            <div class="phone-event">
              <h2 class="card-title">{t}</h2>
              <p>{w}</p>
              <a href="https://explore.4us.co/events/{event_id}" aria-label="Explore events from {t}">Details {ICON_NEXT}</a>
            </div>
          </article>'''


PRESENTER_PAGE = os.path.join(ROOT, "presenters", "index.html")
P_START, P_END = "<!-- presenter-data:start -->", "<!-- presenter-data:end -->"


def write_presenters(events):
    """Give the presenter page every upcoming event (next 21 days), so presenters can filter by niche."""
    if not os.path.exists(PRESENTER_PAGE):
        return
    page = open(PRESENTER_PAGE, encoding="utf-8").read()
    if P_START not in page or P_END not in page:
        return
    horizon = datetime.now(timezone.utc).timestamp() + 21 * 86400
    rows = []
    for ev in events:
        if ev["_start"].timestamp() > horizon:
            continue
        art = (ev.get("guestArtwork") or {}).get("url") or (ev.get("artwork") or {}).get("url") or ""
        rows.append({"id": ev["id"], "t": ev.get("title", "").strip(), "s": ev["startAt"],
                     "v": (ev.get("venue") or "").strip(), "c": (ev.get("city") or "").strip(),
                     "u": ev.get("ticketUrl") or "", "a": (BASE + art) if art.startswith("/") else art,
                     "d": (ev.get("description") or "")[:400]})
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    block = P_START + '<script type="application/json" id="pdata">' + data + "</script>" + P_END
    page = re.sub(re.escape(P_START) + r".*?" + re.escape(P_END), lambda m: block, page, flags=re.S)
    open(PRESENTER_PAGE, "w", encoding="utf-8").write(page)
    print(f"presenter page: {len(rows)} events")


SB = "https://gcjzdqdzbodxauoafsib.supabase.co/rest/v1/events"
SB_KEY = "sb_publishable_RaOkJKsAoqUbhi4ZqEogRw_gMptuEcr"  # public read-only key (the app ships it too)


def supabase_events():
    """Read-only fallback: the same public events Explore shows, straight from the database."""
    now = datetime.now(timezone.utc)
    q = ("?select=id,title,starts_at,venue,address,external_link,image_url,description"
         "&status=eq.published&visibility=eq.public&starts_at=gte." + now.strftime("%Y-%m-%dT%H:%M:%SZ") +
         "&order=starts_at&limit=2000")
    req = urllib.request.Request(SB + q, headers={"apikey": SB_KEY, "User-Agent": "4Us-made-site-refresh"})
    with urllib.request.urlopen(req, timeout=30) as r:
        rows = json.loads(r.read())
    out = []
    for e in rows:
        try:
            st = datetime.fromisoformat(e["starts_at"].replace("Z", "+00:00"))
        except Exception:
            continue
        out.append({"id": str(e["id"]), "title": e.get("title") or "", "startAt": st.isoformat(), "_start": st,
                    "venue": e.get("venue") or "", "city": "", "ticketUrl": e.get("external_link") or "",
                    "artwork": {"url": e.get("image_url") or ""}, "description": e.get("description") or ""})
    print("read", len(out), "events from the database")
    return out


def main():
    page = open(PAGE, encoding="utf-8").read()
    if START not in page or END not in page:
        sys.exit("markers not found in index.html")
    try:
        feed = json.loads(get(FEED))
    except Exception as e:
        print("feed not readable, home flyers left as is:", e)
        try:
            write_presenters(supabase_events())
        except Exception as e2:
            print("presenter page not updated:", e2)
        return
    now = datetime.now(timezone.utc)
    events = []
    for ev in feed.get("events", []):
        try:
            ev["_start"] = datetime.fromisoformat(ev["startAt"].replace("Z", "+00:00"))
        except Exception:
            continue
        if ev["_start"] >= now and ev.get("title"):
            events.append(ev)
    events.sort(key=lambda e: e["_start"])
    try:
        write_presenters(events)
    except Exception as e:
        print("presenter page not updated:", e)
    os.makedirs(IMG_DIR, exist_ok=True)
    slides, used = [], set()
    for ev in events:
        if len(slides) >= MAX:
            break
        try:
            img = save_flyer(ev)
        except Exception as e:
            print("skipped flyer", ev.get("id"), e)
            continue
        if img:
            used.add(os.path.basename(img))
            slides.append((ev, img))
    if len(slides) < 3:
        print("fewer than 3 upcoming events with flyers, page left as is")
        return
    featured = min(1, len(slides) - 1)
    block = "\n".join(slide(ev, img, i == featured) for i, (ev, img) in enumerate(slides))
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), START + "\n" + block + "\n          " + END, page, flags=re.S)
    open(PAGE, "w", encoding="utf-8").write(new)
    for f in os.listdir(IMG_DIR):
        if f not in used:
            os.remove(os.path.join(IMG_DIR, f))
    print(f"updated {len(slides)} flyers")


if __name__ == "__main__":
    main()
