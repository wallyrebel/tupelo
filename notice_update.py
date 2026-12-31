from datetime import datetime, timezone
from hashlib import sha256
import html
import os

from rss_to_wp.wordpress.client import WordPressClient



def require(value, reason):
    if not value:
        raise SystemExit(reason)


site = os.environ["WORDPRESS_BASE_URL"].rstrip("/")
require(site == "https://newstupelo.com", "Different site")
require(datetime.now(timezone.utc) < datetime(2026, 12, 31, 6, tzinfo=timezone.utc), "Update expired")
username = os.environ["WORDPRESS_USERNAME"]
password = os.environ["WORDPRESS_APP_PASSWORD"]
client = WordPressClient(site, username, password)
cases = [[{'id': 3715, 'slug': 'tupelo-girls-to-face-leake-academy-winners-of-10-straight', 'link': 'https://newstupelo.com/tupelo-news/tupelo-girls-to-face-leake-academy-winners-of-10-straight/', 'status': 'publish', 'date_gmt': '2026-12-31T04:13:34', 'modified_gmt': '2026-12-31T04:13:34', 'author': 2, 'categories': [3], 'featured_media': 3714, 'tags': [22]}, {'title': '0ad26adc898c999770638382ec00ae6b54f56e6ef6c0cea0ef4a7315e1bb9f31', 'content': 'ce875c2d5e35b89cf5e1058e85326307426a08fb62a9245f60ea21392d573234', 'excerpt': '53994010213d70ba496f7f523d92dcd7a27cceaac6797b7a746a76c798b4ad02'}, 'd7afe800-b761-4572-9353-5377d3c75009', ['Both teams lost to Madison-Ridgeland Academy, but in different ways.', 'Tupelo lost to Madison-Ridgeland Academy, while Leake beat Madison-Ridgeland by one point.', '<p><em>Correction, Dec. 30, 2026. An earlier version incorrectly said both teams lost to Madison-Ridgeland Academy. Leake Academy <a href="https://www.maxpreps.com/ms/basketball/girls/game/leake-academy-madden-vs-madison-ridgeland-academy/12-19-2026/?c=5e44c982-0a13-472f-af1e-df26c11053fe">won 45-44 on Dec. 19</a>.</em></p>']]]

def checked(case):
    expected, hashes, source, paragraphs = case
    endpoint = client._api_url("posts/" + str(expected["id"]))
    for name in ["autosaves", "revisions"]:
        r = client.session.get(endpoint+"/"+name, params={"context": "edit", "per_page": 1},
                               timeout=20, allow_redirects=False)
        require(r.status_code == 200 and r.json() == [], "Check pending WordPress "+name+" on "+str(expected["id"]))
    r = client.session.get(endpoint, params={"context":"edit"}, timeout=20, allow_redirects=False)
    require(r.status_code == 200, "Cannot read original post")
    post = r.json()
    for field, value in expected.items():
        require((sorted(post[field]) if field=="tags" else post[field]) == value, "Changed "+field)
    for field, value in hashes.items():
        require(sha256(html.unescape(post[field]["rendered"].strip()).encode()).hexdigest() == value,
                "Changed "+field)
    raw = post["content"]["raw"]
    marker = "<p><em>Source:"
    old, new, insertion = paragraphs
    require(raw.count(marker)==1 and source in raw and insertion not in raw,"Source changed")
    if old:
        require(raw.count(old)==1, "Check original sentence")
        raw = raw.replace(old,new)
    return endpoint, raw.replace(marker,insertion+chr(10)+marker)

ready = [checked(c) for c in cases]
print("Confirmed Tupelo post 3715 with original sources and no pending revisions")
if os.environ["APPLY_UPDATE"] == "true":
    for case, (endpoint, body) in zip(cases, ready):
        require(checked(case) == (endpoint,body), "Reconcile concurrent edit")
        r = client.session.post(endpoint, json={"content":body},timeout=25,allow_redirects=False)
        require(r.status_code == 200,"Reconcile update before retry")
        p = r.json()
        for field,value in case[0].items():
            if field != "modified_gmt":
                require((sorted(p[field]) if field=="tags" else p[field]) == value,"Inspect "+field)
        require(p["content"]["raw"].strip()==body.strip(), "Inspect public article")
        print("Updated published post",p["id"])
