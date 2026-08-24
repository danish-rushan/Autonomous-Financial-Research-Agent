"""
news_sentiment.py
Tool to fetch news articles and analyze sentiment using VADER (free).
"""

import os
from dotenv import load_dotenv
from newsapi import NewsApiClient
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from typing import Dict, Any, List

load_dotenv()

# Initialize sentiment analyzer (free, runs locally)
analyzer = SentimentIntensityAnalyzer()


def analyze_sentiment(text: str) -> Dict[str, Any]:
    """
    Analyze sentiment of a text using VADER.
    
    Returns:
        Dictionary with sentiment scores
    """
    scores = analyzer.polarity_scores(text)
    
    # Determine overall sentiment label
    compound = scores["compound"]
    if compound >= 0.05:
        label = "positive"
    elif compound <= -0.05:
        label = "negative"
    else:
        label = "neutral"
    
    return {
        "label": label,
        "compound_score": compound,
        "positive": scores["pos"],
        "neutral": scores["neu"],
        "negative": scores["neg"]
    }


def get_news_sentiment(query: str, num_articles: int = 5, lookback_days: int = 7) -> Dict[str, Any]:
    """
    Fetch news articles and analyze their sentiment.
    
    Args:
        query: Company name or topic to search
        num_articles: Number of articles to fetch
        lookback_days: How many days back to search (NewsAPI free tier limit: 30 days)
    
    Returns:
        Dictionary with articles and overall sentiment analysis
    """
    api_key = os.getenv("NEWS_API_KEY")
    
    if not api_key:
        return {
            "query": query,
            "error": "NEWS_API_KEY not found in .env file",
            "status": "failed"
        }
    
    try:
        newsapi = NewsApiClient(api_key=api_key)
        
        # Search for news
        articles_data = newsapi.get_everything(
            q=query,
            language="en",
            sort_by="relevancy",
            page_size=num_articles
        )
        
        articles = articles_data.get("articles", [])
        
        if not articles:
            return {
                "query": query,
                "articles": [],
                "overall_sentiment": {"label": "neutral", "compound_score": 0.0},
                "status": "success"
            }
        
        # Analyze sentiment for each article
        analyzed_articles = []
        compound_scores = []
        
        for article in articles:
            title = article.get("title", "")
            description = article.get("description", "") or ""
            content = article.get("content", "") or ""
            
            # Combine title and description for analysis
            text_to_analyze = f"{title}. {description}"
            sentiment = analyze_sentiment(text_to_analyze)
            compound_scores.append(sentiment["compound_score"])
            
            analyzed_articles.append({
                "title": title,
                "source": article.get("source", {}).get("name", "Unknown"),
                "url": article.get("url", ""),
                "published_at": article.get("publishedAt", ""),
                "sentiment": sentiment
            })
        
        # Calculate overall sentiment
        avg_compound = sum(compound_scores) / len(compound_scores) if compound_scores else 0.0
        
        if avg_compound >= 0.05:
            overall_label = "positive"
        elif avg_compound <= -0.05:
            overall_label = "negative"
        else:
            overall_label = "neutral"
        
        return {
            "query": query,
            "num_articles": len(analyzed_articles),
            "articles": analyzed_articles,
            "overall_sentiment": {
                "label": overall_label,
                "compound_score": round(avg_compound, 3),
                "article_sentiments": {
                    "positive": sum(1 for a in analyzed_articles if a["sentiment"]["label"] == "positive"),
                    "neutral": sum(1 for a in analyzed_articles if a["sentiment"]["label"] == "neutral"),
                    "negative": sum(1 for a in analyzed_articles if a["sentiment"]["label"] == "negative")
                }
            },
            "source": "newsapi + vader",
            "status": "success"
        }
        
    except Exception as e:
        return {
            "query": query,
            "error": str(e),
            "status": "failed"
        }


# Test when run directly
if __name__ == "__main__":
    print("📰 Testing news_sentiment tool...")
    print("=" * 50)
    
    result = get_news_sentiment("Microsoft", num_articles=3)
    
    if result["status"] == "success":
        print(f"✅ Found {result['num_articles']} articles about '{result['query']}'")
        print(f"\n📊 Overall Sentiment: {result['overall_sentiment']['label'].upper()}")
        print(f"   Compound Score: {result['overall_sentiment']['compound_score']}")
        print(f"   Breakdown: {result['overall_sentiment']['article_sentiments']}")
        
        print(f"\n📝 Top 3 Articles:")
        for i, article in enumerate(result["articles"][:3], 1):
            print(f"\n{i}. {article['title']}")
            print(f"   Source: {article['source']}")
            print(f"   Sentiment: {article['sentiment']['label']} (score: {article['sentiment']['compound_score']})")
    else:
        print(f"❌ Error: {result['error']}")