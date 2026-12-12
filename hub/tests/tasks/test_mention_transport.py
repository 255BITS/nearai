import os
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import requests

from hub.tasks.twitter_client import get_latest_mentions


def page(items, **meta):
    response = Mock(status_code=200)
    response.json.return_value = {"data": items, "meta": meta}
    return response


def mention(item_id):
    return {
        "id": str(item_id),
        "text": "example",
        "author_id": "8",
        "created_at": "2026-01-01T12:00:00.000Z",
    }


@patch.dict(os.environ, {"TWITTER_BEARER_TOKEN": "example"})
@patch("hub.tasks.twitter_client.requests.get")
class TestMentionTransport(unittest.IsolatedAsyncioTestCase):
    async def test_search_and_pagination_preserve_scheduler_contract(self, get):
        get.side_effect = [
            page([mention(1)], next_token="page-two"),
            page([mention(2), mention(3)]),
        ]
        tweets = await get_latest_mentions("test", 1, limit_per_run=2)
        self.assertEqual([item.id for item in tweets], [1, 2])
        self.assertEqual(tweets[0].data, mention(1))
        self.assertEqual(tweets[0]["id"], "1")
        self.assertEqual(tweets[0].text, "example")
        self.assertEqual(tweets[0].author_id, 8)
        self.assertEqual(tweets[0].created_at, datetime(2026, 1, 1, 12, tzinfo=timezone.utc))
        first, second = get.call_args_list
        self.assertEqual(first.args, ("https://api.x.com/2/tweets/search/recent",))
        self.assertEqual(first.kwargs["params"]["query"], "@test")
        self.assertEqual(first.kwargs["params"]["start_time"], "1970-01-01T00:00:01Z")
        self.assertIn("author_id", first.kwargs["params"]["tweet.fields"].split(","))
        self.assertEqual(first.kwargs["headers"]["Authorization"], "Bearer example")
        self.assertNotIn("next_token", first.kwargs["params"])
        self.assertEqual(second.kwargs["params"]["next_token"], "page-two")
        self.assertFalse(first.kwargs["allow_redirects"])
        self.assertEqual(first.kwargs["timeout"], (5, 20))

    async def test_redirect_is_not_a_successful_search(self, get):
        get.return_value = Mock(status_code=302)
        self.assertIsNone(await get_latest_mentions("test", None))
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        get.return_value.json.assert_not_called()

    async def test_reject_missing_credentials_before_network(self, get):
        with patch.dict(os.environ, {"TWITTER_BEARER_TOKEN": ""}):
            self.assertIsNone(await get_latest_mentions("test", None))
        get.assert_not_called()

    async def test_retains_completed_pages_on_rate_limit(self, get):
        get.side_effect = [page([mention(5)], next_token="second"), Mock(status_code=429)]
        tweets = await get_latest_mentions("test", None)
        self.assertEqual([item.id for item in tweets], [5])

    async def test_logs_do_not_include_credentials_or_response_content(self, get):
        get.side_effect = requests.Timeout("sensitive response content")
        with self.assertLogs("hub.tasks.twitter_client") as output:
            self.assertIsNone(await get_latest_mentions("test", None))
        self.assertNotIn("sensitive", str(output.output))
        self.assertNotIn("example", str(output.output))

    async def test_empty_page_stops_pagination(self, get):
        get.return_value = page([], next_token="unused")
        self.assertIsNone(await get_latest_mentions("test", None))
        get.assert_called_once()
