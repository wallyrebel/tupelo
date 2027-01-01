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
require(datetime.now(timezone.utc) < datetime(2027, 1, 1, 6, tzinfo=timezone.utc), "Update expired")
username = os.environ["WORDPRESS_USERNAME"]
password = os.environ["WORDPRESS_APP_PASSWORD"]
client = WordPressClient(site, username, password)
expected = {'id': 3722, 'slug': 'undefeated-tupelo-horn-lake-girls-set-for-district-matchup', 'link': 'https://newstupelo.com/tupelo-news/undefeated-tupelo-horn-lake-girls-set-for-district-matchup/', 'status': 'publish', 'date_gmt': '2027-01-01T04:06:04', 'modified_gmt': '2027-01-01T04:06:04', 'author': 2, 'categories': [3], 'featured_media': 3721, 'tags': [22]}
hashes = {'title': 'f26467ad175faccfb8e440750afac289a55e89fce1585568181aabebb4b48f62', 'content': 'd528b263b78602d6f6d429f0d52a32bbd921797bc1675de658dd8460700eaeac', 'excerpt': '5a9fcd2b6a624cf7e1660e7da9a61621a14442a6ef6aec6c8301cc248e9bc999'}
source = 'https://www.maxpreps.com/ms/basketball/girls/game/horn-lake-vs-tupelo/1-5-2027/?c=d5ac27ba-5ca6-49d6-80ce-bf973d265023'
copy = {'title': 'Tupelo and Horn Lake girls take matching 3-0 district records into Jan. 5 game', 'excerpt': 'Tupelo and Horn Lake each held their first three district opponents under 45 points. The girls play at 6 p.m. Tuesday, Jan. 5, at Horn Lake. The boys follow at 7:30 p.m.'}

def checked():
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
    require(raw.count(marker)==1 and source in raw and "Correction," not in raw, "Check article")
    require(post["title"]["raw"]=="Undefeated Tupelo, Horn Lake girls set for district matchup","Review headline")
    note = "<p><em>Correction, Dec. 31, 2026. An earlier headline described both girls teams as undefeated. Each went 3-0 in district play in December. Tupelo finished the month 8-6 overall and Horn Lake was 12-3.</em></p>"
    return endpoint, raw.replace(marker,note+chr(10)+marker)

endpoint, body = checked()
print("Confirmed Tupelo post 3722 and no pending changes")
if os.environ["APPLY_UPDATE"]=="true":
    require(checked()==(endpoint,body),"Review concurrent change")
    r=client.session.post(endpoint,json={**copy,"content":body},timeout=25,allow_redirects=False)
    require(r.status_code==200,"Reconcile before any retry")
    p=r.json()
    for field,value in expected.items():
        if field!="modified_gmt":
            require((sorted(p[field]) if field=="tags" else p[field])==value,"Inspect "+field)
    for field,value in {**copy,"content":body}.items():
        require(p[field]["raw"].strip()==value.strip(),"Inspect "+field)
    print("Verified update to Tupelo 3722")

