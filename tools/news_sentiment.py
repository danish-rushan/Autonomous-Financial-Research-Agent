
"""
news_sentiment.py
Fetches recent company news with date filtering and VADER sentiment.
"""

import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from newsapi import NewsApiClient
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

load_dotenv()

analyzer = SentimentIntensityAnalyzer()


def get_news_sentiment(
    query: str,
    num_articles: int = 5,
    lookback_days: int = 7
):
    if not query or not query.strip():
        return {"status": "failed", "error": "Search query is required."}

    if not 1 <= num_articles <= 100:
        return {"status": "failed", "error": "num_articles must be between 1 and 100."}

    if not 1 <= lookback_days <= 30:
        return {"status": "failed", "error": "lookback_days must be between 1 and 30 (NewsAPI limit)."}

    api_key = os.getenv("NEWS_API_KEY")

    if not api_key:
        return {"status": "failed", "error": "NEWS_API_KEY is missing from .env."}

    now = datetime.now(timezone.utc)
    from_date = (now - timedelta(days=lookback_days)).date().isoformat()
    to_date = now.date().isoformat()

    try:
        client = NewsApiClient(api_key=api_key)

        response = client.get_everything(
            q=query.strip(),
            from_param=from_date,
            to=to_date,
            language="en",
            sort_by="publishedAt",
            page_size=num_articles
        )

        if response.get("status") != "ok":
            return {
                "status": "failed",
                "error": response.get("message", "NewsAPI request failed."),
                "retrieved_at": now.isoformat()
            }

        articles = []

        for article in response.get("articles", []):
            title = article.get("title")
            description = article.get("description") or ""
            content = article.get("content") or ""

            if not title:
                continue

            text = f"{title}. {description}. {content}"
            scores = analyzer.polarity_scores(text)

            compound = scores["compound"]

            if compound >= 0.05:
                sentiment = "positive"
            elif compound <= -0.05:
                sentiment = "negative"
            else:
                sentiment = "neutral"

            articles.append({
                "title": title,
                "description": description,
                "source": (article.get("source") or {}).get("name"),
                "url": article.get("url"),
                "published_at": article.get("publishedAt"),
                "sentiment": sentiment,
                "sentiment_score": compound
            })

        if articles:
            average_score = sum(
                article["sentiment_score"] for article in articles
            ) / len(articles)

            if average_score >= 0.05:
                overall = "positive"
            elif average_score <= -0.05:
                overall = "negative"
            else:
                overall = "neutral"
        else:
            average_score = None
            overall = "unavailable"

        return {
            "query": query,
            "lookback_days": lookback_days,
            "date_range": {
                "from": from_date,
                "to": to_date
            },
            "article_count": len(articles),
            "articles": articles,
            "overall_sentiment": overall,
            "average_sentiment_score": average_score,
            "sentiment_method": "VADER",
            "retrieved_at": now.isoformat(),
            "source": "NewsAPI",
            "status": "success" if articles else "partial"
        }

    except Exception as e:
        return {
            "query": query,
            "status": "failed",
            "retrieved_at": now.isoformat(),
            "error": str(e)
        }


if __name__ == "__main__":
    result = get_news_sentiment("Microsoft", 5, 7)
    print(result)
