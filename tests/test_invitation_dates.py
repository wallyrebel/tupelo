from datetime import datetime, timezone
from time import gmtime

import pytest

from rss_to_wp.feeds.filter import expired_invitation, parse_entry_date


NOTICE = "Join our friends for Cookies with Santa TODAY! December 21 | 4–5:30 PM"
POSTED = datetime(2026, 12, 21, 16, 45, tzinfo=timezone.utc)
MIDNIGHT = datetime(2026, 12, 22, 6, tzinfo=timezone.utc)


def test_dated_invitation_expires_at_local_midnight():
    parsed = parse_entry_date({"published_parsed": gmtime(POSTED.timestamp())})
    assert parsed == POSTED
    assert not expired_invitation(NOTICE, parsed, MIDNIGHT.replace(hour=5, minute=59))
    assert expired_invitation(NOTICE, parsed, MIDNIGHT)


@pytest.mark.parametrize("text", [
    NOTICE + " and tomorrow", NOTICE + " and December 22", NOTICE + " postponed",
    NOTICE.replace("December 21", "December 21–23"),
    NOTICE.replace("December 21", "December 23"),
    "Today the board voted on December 21 at 4 PM.",
    "Join us today for details about the next meeting.",
])
def test_multi_day_updates_and_reports_stay_eligible(text):
    assert not expired_invitation(text, POSTED, MIDNIGHT)
