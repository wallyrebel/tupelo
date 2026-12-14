"""Update the December 14 BabyDega notice against the school’s flyer and entry form."""
import os
from datetime import datetime, timezone
from email.utils import format_datetime

import requests


BASE = "https://newstupelo.com"
ENDPOINT = BASE + "/wp-json/wp/v2/posts/3511"
LINK = BASE + "/tupelo-news/tupelo-to-host-baby-crawling-race-dec-15/"
FLYER = "https://www.facebook.com/670640398402339/posts/1795957505870617"
FORM = "https://docs.google.com/forms/d/e/1FAIpQLSffFmliTXyh8b1Nco-bpV3bhyeE56vPSrRvNVDvvyDdgLLT8Q/viewform"
STAMP = "2026-12-14T18:02:33"
INTRO = "Tupelo will hold its first BabyDega Race on Dec. 15 in the Dome, according to a notice shared by the Tupelo Public School District."
OLD_BODY = (
    f"<p>{INTRO}</p>\n"
    "<p>Organizers said eight spots are available for crawling children.</p>\n"
    f'<p><em>Source: <a href="{FLYER}" target="_blank" rel="noopener">Original Article</a></em></p>\n'
)
OLD_EXCERPT = "<p>Tupelo will hold its first BabyDega Race on Dec. 15 in the Dome. Organizers said eight spots are available.</p>\n"
BODY = (
    f"<p>{INTRO}</p>\n"
    "<p>The race is scheduled for halftime of the boys basketball game against Lewisburg at the Tupelo High School Dome. The game tips off at 7 p.m.</p>\n"
    "<p>The school's registration form listed Dec. 10 as the deadline and limited the field to the first eight eligible racers. Each baby must crawl independently, with one adult at the start and another at the finish. Every participant gets a prize. The winner receives a trophy and a baby gift basket.</p>\n"
    '<p><em>An earlier version described eight places as available. Eight was the registration limit.</em></p>\n'
    f'<p>Read the <a href="{FLYER}">school district notice</a> and the <a href="{FORM}">Tupelo Athletics race rules</a>.</p>'
)
EXCERPT = "Tupelo's BabyDega Race is at halftime of the Dec. 15 boys basketball game against Lewisburg. The game tips off at 7 p.m. at the THS Dome."
IDENTITY = dict(id=3511, status="publish", link=LINK, date_gmt=STAMP, author=2, categories=[3], tags=[], featured_media=3510)


def check_identity(post):
    if any(post.get(k) != v for k, v in IDENTITY.items()) or post["title"]["rendered"] != "Tupelo to host baby crawling race Dec. 15":
        raise ValueError("Post identity changed")


def pending(post):
    check_identity(post)
    if post["content"]["raw"].strip() == BODY and post["excerpt"]["raw"].strip() == EXCERPT:
        return False
    if post["modified_gmt"] != STAMP or post["content"]["rendered"] != OLD_BODY or post["excerpt"]["rendered"] != OLD_EXCERPT:
        raise ValueError("The published article has changed since the editorial review")
    return True


def read(session):
    reply = session.get(ENDPOINT, params={"context": "edit"}, allow_redirects=False, timeout=20)
    if reply.status_code != 200:
        raise RuntimeError(f"Article read returned HTTP {reply.status_code}")
    return reply.json()


def main():
    if os.environ["WORDPRESS_BASE_URL"].rstrip("/") != BASE:
        raise ValueError("Unexpected publisher host")
    with requests.Session() as session:
        session.auth = (os.environ["WORDPRESS_USERNAME"], os.environ["WORDPRESS_APP_PASSWORD"])
        if pending(read(session)):
            timestamp = datetime.fromisoformat(STAMP).replace(tzinfo=timezone.utc)
            reply = session.post(ENDPOINT, json={"content": BODY, "excerpt": EXCERPT},
                                 headers={"If-Unmodified-Since": format_datetime(timestamp, usegmt=True)},
                                 allow_redirects=False, timeout=25)
            if reply.status_code != 200:
                raise RuntimeError(f"Correction returned HTTP {reply.status_code}. Reconcile the post before any retry.")
        if pending(read(session)):
            raise RuntimeError("Correction was not saved")
    print(f"Verified corrected body and excerpt on published post 3511 at {LINK}")


if __name__ == "__main__":
    main()
