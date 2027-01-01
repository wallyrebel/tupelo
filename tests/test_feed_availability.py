import json
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace

import pytest
import requests

from rss_to_wp import cli
from rss_to_wp.config import FeedConfig, load_feeds_config
from rss_to_wp.feeds import parser
from rss_to_wp.rewriter.openai_client import OpenAIRewriter


def test_verified_records_preserve_headline_scope_and_honor_holds(monkeypatch):
    feeds = load_feeds_config(Path(__file__).parents[1] / "feeds.yaml").feeds
    records, = [f for f in feeds if f.name == "Tupelo verified public records"]
    editor = OpenAIRewriter(api_key="offline-test")
    monkeypatch.setattr(editor, "_rate_limit", lambda: None)
    reply = Mock()
    message = Mock()
    reply.choices = [SimpleNamespace(message=message)]
    monkeypatch.setattr("rss_to_wp.rewriter.openai_client.create_model_completion",
                        Mock(return_value=reply))
    headline = "Tupelo and Horn Lake girls take 3-0 district records into Tuesday's game"
    body = "Tupelo is 8-6 overall. Horn Lake is 12-3. Both teams are 3-0 in district games."
    message.content = json.dumps({"headline": "Undefeated girls teams meet", "body": body})
    story = editor.rewrite(body, headline, use_original_title=records.use_original_title)
    assert story["headline"] == headline and story["body"] == body
    message.content = json.dumps({"hold": True})
    assert editor.rewrite(body, headline, use_original_title=records.use_original_title) == "skipped"


@pytest.mark.parametrize("body,errors", [
    (b'<rss version="2.0"><channel><title>News</title></channel></rss>', 0),
    (b'<html><body>Service unavailable</body></html>', 1),
    (None, 1),
])
def test_empty_source_and_failed_fetch_have_different_results(monkeypatch, body, errors):
    response = Mock(content=body, url="https://example.org/news", headers={})
    fetch = Mock(return_value=response, side_effect=requests.Timeout if body is None else None)
    monkeypatch.setattr(parser.requests, "get", fetch)
    result = cli.process_feed(FeedConfig(name="News", url=response.url), Mock(), Mock(), Mock(), Mock(),
                              False, 48, Mock())
    assert result == (0, 0, errors)
    assert fetch.call_args.kwargs["timeout"] == (10, 30)


def test_editorially_accepted_story_with_no_optional_image(monkeypatch):
    editor, wp = Mock(), Mock()
    title = "Library moves Thursday meeting to the auditorium"
    body = "The public library moved Thursday's board meeting to the auditorium while repairs continue in its usual meeting room."
    editor.rewrite.return_value = {"headline": title, "body": "<p>" + body + "</p>"}
    wp.create_post.return_value = {"id": 10, "link": "https://example.org/story"}
    monkeypatch.setattr(cli, "find_rss_image", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "find_fallback_image", lambda **kwargs: None)
    result = cli.process_entry({"title": title, "summary": body, "link": "https://library.example/meeting"},
                               FeedConfig(name="Library", url="https://library.example/feed"),
                               Mock(), editor, wp, False, Mock())
    assert result == wp.create_post.return_value
    wp.upload_media.assert_not_called()
    assert wp.create_post.call_args.kwargs["featured_media_id"] is None


@pytest.mark.parametrize("matches", [0, 1, 2])
def test_targeted_recovery_never_processes_sibling_or_ambiguous_items(monkeypatch, matches):
    target = "https://theatre.example/auditions"
    siblings = [{"link": "https://theatre.example/other", "title": "Other announcement"}]
    items = siblings + [{"link": target, "title": "Auditions", "id": str(i)} for i in range(matches)]
    monkeypatch.setattr(cli, "parse_feed", lambda url: SimpleNamespace(entries=items))
    monkeypatch.setattr(cli, "pick_entries", lambda entries, **kwargs: entries)
    store = Mock()
    store.is_processed.return_value = True
    writer, wp = Mock(), Mock()
    result = cli.process_feed(FeedConfig(name="Theatre", url="https://theatre.example/feed"),
                              Mock(), store, writer, wp, False, 48, Mock(), only_source_url=target)
    assert result == ((0, 1, 0) if matches == 1 else (0, 0, 1))
    assert store.is_processed.call_count == (1 if matches == 1 else 0)
    if matches == 1:
        store.is_processed.assert_called_with(cli.generate_entry_key(items[-1], "https://theatre.example/feed"))
    writer.rewrite.assert_not_called()
    wp.create_post.assert_not_called()
