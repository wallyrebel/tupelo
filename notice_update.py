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
require(datetime.now(timezone.utc) < datetime(2026, 12, 23, 6, tzinfo=timezone.utc), "Update expired")
username = os.environ["WORDPRESS_USERNAME"]
password = os.environ["WORDPRESS_APP_PASSWORD"]
client = WordPressClient(site, username, password)
expected = {'id': 3595, 'slug': 'cookies-with-santa-set-for-downtown-tupelo', 'link': 'https://newstupelo.com/tupelo-news/cookies-with-santa-set-for-downtown-tupelo/', 'categories': [3], 'status': 'publish', 'date_gmt': '2026-12-22T06:02:13', 'modified_gmt': '2026-12-22T06:02:13', 'author': 2, 'featured_media': 3594, 'tags': []}
fingerprints = {'title': '5874cd866ece7a625cc67b0f7563329b32462f787498e301900689f9ce8e810f', 'content': '609c2123b0db4fb78cfef34ac8a7334e00a505cc550663028af74be3af5b5cd8', 'excerpt': '1355d6a48a041b00ef3d71924525a8a75fbb33cab1cdfd0f6a99926bff836282'}
copy = {'title': 'Downtown Tupelo’s Cookies with Santa was scheduled for Dec. 21', 'excerpt': 'Community Bank scheduled Cookies with Santa for 4 to 5:30 p.m. Dec. 21 at 307 W. Main St. in downtown Tupelo.', 'note': 'Editor’s note, Dec. 22, 2026. This notice was published after the scheduled event time. The headline has been updated to make the date clear.'}


def corrected():
    r = client.session.get(client._api_url("posts/3595"), params={"context":"edit"},
                           timeout=20, allow_redirects=False)
    require(r.status_code == 200, "Cannot read original post")
    p = r.json()
    for field, value in expected.items():
        current = sorted(p[field]) if field == "tags" else p[field]
        require(value == current, "Original metadata changed on " + field)
    for field, value in fingerprints.items():
        require(sha256(html.unescape(p[field]["rendered"].strip()).encode()).hexdigest() == value,
                "Original text changed on " + field)
    raw = p["content"]["raw"]
    require("1627002659462432" in raw and "Dec. 21" in raw, "The announcement changed")
    require(raw.count("<p><em>Source:") == 1, "Source format changed")
    updated = raw.replace("<p><em>Source:", "<p><em>"+copy["note"]+"</em></p>\n<p><em>Source:", 1)
    return dict(title=copy["title"],excerpt=copy["excerpt"],content=updated)


data = corrected()
print("Verified article 3595, text fingerprints, metadata and reviewed revision")
if os.environ["APPLY_UPDATE"] == "true":
    require(corrected() == data,"Stop on concurrent changes")
    response = client.session.post(client._api_url("posts/3595"),json=data,timeout=25,allow_redirects=False)
    require(response.status_code==200,"Reconcile result before retry")
    current = response.json()
    require(current["link"] == expected["link"] and current["status"] == "publish"
            and current["featured_media"]==3594 and copy["note"] in current["content"]["raw"],
            "Inspect public article")
    print("Corrected published post 3595")
