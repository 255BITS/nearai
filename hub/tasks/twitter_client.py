"""Read public mentions using the recent-search API and a bearer token."""

import asyncio
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

TWEET_LIMIT_PER_RUN = 1000

TWEET_FIELDS = [
    "article",
    "attachments",
    "author_id",
    "card_uri",
    "community_id",
    "context_annotations",
    "conversation_id",
    "created_at",
    "display_text_range",
    # "edit_controls",  contains unserializable datetime
    "edit_history_tweet_ids",
    "entities",
    "geo",
    "id",
    "in_reply_to_user_id",
    "lang",
    "media_metadata",
    "note_tweet",
    "possibly_sensitive",
    "public_metrics",
    "referenced_tweets",
    "reply_settings",
    "scopes",
    "source",
    "text",
    "withheld",
]


class Mention(dict[str, Any]):
    """Expose the raw post and the typed fields used by the event scheduler."""

    def __init__(self, raw: dict[str, Any]) -> None:
        """Preserve the API payload and parse the fields used for scheduling."""
        super().__init__(raw)
        self.data = raw
        self.id = int(raw["id"])
        self.author_id = int(raw["author_id"]) if raw.get("author_id") else None
        self.text = raw["text"]
        self.created_at = datetime.fromisoformat(raw["created_at"])


@dataclass
class SearchPage:
    """A page from the X recent-search endpoint."""

    data: list[Mention]
    meta: dict[str, Any]


class MentionsClient:
    """Use bearer-only search for the mentions worker."""

    def search_recent_tweets(
        self, *, query: str, tweet_fields: list[str], max_results: int, start_time: str, next_token: str | None = None
    ) -> SearchPage:
        """Fetch a single page without forwarding bearer credentials to redirects."""
        token = os.getenv("TWITTER_BEARER_TOKEN")
        if not token:
            raise RuntimeError("TWITTER_BEARER_TOKEN is required for mention polling")
        params = {
            "query": query,
            "tweet.fields": ",".join(tweet_fields),
            "max_results": str(max_results),
            "start_time": start_time,
        }
        if next_token:
            params["next_token"] = next_token
        response = requests.get(
            "https://api.x.com/2/tweets/search/recent",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            allow_redirects=False,
            timeout=(5, 20),
        )
        if response.status_code != 200:
            raise requests.HTTPError(f"Recent search returned HTTP {response.status_code}", response=response)
        payload = response.json()
        return SearchPage([Mention(item) for item in payload.get("data", [])], payload.get("meta", {}))


client = MentionsClient()


async def get_latest_mentions(
    user_name: str, timestamp: float | None, max_results: int = 10, limit_per_run: int = TWEET_LIMIT_PER_RUN
) -> list[Mention] | None:
    """Collect up to the configured limit, preserving earlier pages on a subsequent request failure."""
    start = (
        datetime.fromtimestamp(timestamp, tz=timezone.utc)
        if timestamp
        else datetime.now(tz=timezone.utc) - timedelta(hours=1)
    )
    tweets: list[Mention] = []
    next_token = None
    while len(tweets) < limit_per_run:
        try:
            page = await asyncio.to_thread(
                client.search_recent_tweets,
                query=f"@{user_name}",
                tweet_fields=TWEET_FIELDS,
                max_results=max_results,
                start_time=start.isoformat().replace("+00:00", "Z"),
                next_token=next_token,
            )
        except requests.HTTPError as exc:
            logger.warning(
                "Recent search returned HTTP %s", exc.response.status_code if exc.response is not None else "error"
            )
            break
        except (requests.RequestException, RuntimeError, ValueError, KeyError, TypeError, AttributeError) as exc:
            logger.warning("Recent search failed (%s)", type(exc).__name__)
            break
        if not page.data:
            break
        tweets.extend(page.data[: limit_per_run - len(tweets)])
        next_token = page.meta.get("next_token")
        if not next_token:
            break
    return tweets or None
