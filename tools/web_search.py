"""
web_search.py
Tool to search the web using DuckDuckGo (free, no API key needed).
"""

from ddgs import DDGS
from typing import Dict, Any, List


def web_search(query: str, num_results: int = 5) -> Dict[str, Any]:
    """
    Search the web for current news and information.
    
    Args:
        query: Search query string
        num_results: Number of results to return (default 5)
    
    Returns:
        Dictionary with search results
    """
    try:
        ddgs = DDGS()
        results = list(ddgs.text(query, max_results=num_results))
        
        formatted_results = []
        for r in results:
            formatted_results.append({
                "title": r.get("title", "No title"),
                "url": r.get("href", "No URL"),
                "snippet": r.get("body", "No snippet")
            })
        
        return {
            "query": query,
            "num_results": len(formatted_results),
            "results": formatted_results,
            "source": "duckduckgo",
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
    print("🌐 Testing web_search tool...")
    print("=" * 50)
    
    results = web_search("Microsoft latest earnings 2024", 3)
    
    if results["status"] == "success":
        print(f"✅ Found {results['num_results']} results for: '{results['query']}'")
        for i, r in enumerate(results["results"], 1):
            print(f"\n{i}. {r['title']}")
            print(f"   URL: {r['url']}")
            print(f"   Snippet: {r['snippet'][:100]}...")
    else:
        print(f"❌ Error: {results['error']}")