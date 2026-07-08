import os
from datetime import datetime, timezone
from typing import Any, Optional

from loguru import logger

from src.core.models import NormalizedMessage
from src.ingest.base import BaseIngestor


class TwitterIngestor(BaseIngestor):
    """Ingesta desde Twitter/X API v2."""

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(source_name="twitter", config=config)
        self.bearer_token: Optional[str] = None
        self.keywords: list[str] = self.config.get("keywords", [])
        self.accounts: list[str] = self.config.get("accounts", [])
        self._client = None
        self._load_credentials()

    def _load_credentials(self):
        self.bearer_token = os.getenv("TWITTER_BEARER_TOKEN") or self.config.get("bearer_token")
        if not self.bearer_token:
            logger.warning("TWITTER_BEARER_TOKEN no configurado")

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import tweepy
            self._client = tweepy.Client(bearer_token=self.bearer_token, wait_on_rate_limit=True)
            return self._client
        except Exception as e:
            logger.error("Error creando cliente Twitter: {e}", e=e)
            raise

    async def collect(self) -> list[NormalizedMessage]:
        if not self.bearer_token:
            logger.warning("Twitter ingest saltado — bearer_token faltante")
            return []

        mensajes: list[NormalizedMessage] = []
        client = self._get_client()

        try:
            if self.keywords:
                query = " OR ".join(self.keywords) + " -is:retweet lang:es"
                tweets = client.search_recent_tweets(
                    query=query,
                    max_results=100,
                    tweet_fields=["created_at", "author_id", "public_metrics"],
                )
                if tweets.data:
                    for tweet in tweets.data:
                        nm = self._tweet_to_message(tweet, tweets.includes)
                        if nm and self.validate(nm):
                            mensajes.append(nm)

            if self.accounts:
                for account in self.accounts:
                    try:
                        user = client.get_user(username=account.replace("@", ""))
                        if user.data:
                            user_tweets = client.get_users_tweets(
                                user.data.id,
                                max_results=50,
                                tweet_fields=["created_at", "public_metrics"],
                            )
                            if user_tweets.data:
                                for tweet in user_tweets.data:
                                    nm = self._tweet_to_message(
                                        tweet, user_name=account
                                    )
                                    if nm and self.validate(nm):
                                        mensajes.append(nm)
                    except Exception as e:
                        logger.error("Error en cuenta {acc}: {e}", acc=account, e=e)

            logger.info("Twitter recolectó {n} tweets", n=len(mensajes))
        except Exception as e:
            logger.error("Error en Twitter collect: {e}", e=e)
        return mensajes

    def _tweet_to_message(
        self, tweet: Any, includes: Any = None, user_name: Optional[str] = None
    ) -> Optional[NormalizedMessage]:
        try:
            metrics = getattr(tweet, "public_metrics", {}) or {}
            ts = tweet.created_at
            if isinstance(ts, datetime) and ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)

            return NormalizedMessage(
                source="twitter",
                text=tweet.text or "",
                timestamp=ts or datetime.now(timezone.utc),
                author=str(tweet.author_id) if tweet.author_id else user_name,
                url=f"https://twitter.com/i/web/status/{tweet.id}",
                metadata={
                    "tweet_id": tweet.id,
                    "retweet_count": metrics.get("retweet_count", 0),
                    "like_count": metrics.get("like_count", 0),
                    "reply_count": metrics.get("reply_count", 0),
                    "quote_count": metrics.get("quote_count", 0),
                },
            )
        except Exception as e:
            logger.debug("Error normalizando tweet: {e}", e=e)
            return None
