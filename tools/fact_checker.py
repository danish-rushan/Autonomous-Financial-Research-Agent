"""
fact_checker.py
Tool to verify claims against multiple sources.
"""

from typing import Dict, Any, List


def fact_check(claim: str, sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Cross-reference a claim against multiple sources.
    
    Args:
        claim: The factual claim to verify (e.g., "Microsoft revenue was $245B in 2024")
        sources: List of source dictionaries with 'value' and 'source_name' keys
    
    Returns:
        Dictionary with verification status and confidence score
    """
    try:
        if not sources:
            return {
                "claim": claim,
                "verified": False,
                "confidence": 0.0,
                "error": "No sources provided for verification",
                "status": "failed"
            }
        
        # Extract values from sources
        values = []
        for s in sources:
            val = s.get("value")
            if val is not None:
                values.append({
                    "value": val,
                    "source": s.get("source_name", "Unknown"),
                    "tier": s.get("reliability_tier", 3)  # Default tier 3
                })
        
        if len(values) < 2:
            return {
                "claim": claim,
                "verified": False,
                "confidence": 0.3,
                "note": "Insufficient sources for cross-verification",
                "sources_checked": len(values),
                "status": "partial"
            }
        
        # Check if values match (within 5% tolerance for numbers)
        if all(isinstance(v["value"], (int, float)) for v in values):
            # Numerical comparison
            base_value = values[0]["value"]
            matches = []
            discrepancies = []
            
            for v in values[1:]:
                if base_value == 0:
                    diff_pct = 100 if v["value"] != 0 else 0
                else:
                    diff_pct = abs(v["value"] - base_value) / abs(base_value) * 100
                
                if diff_pct <= 5:  # 5% tolerance
                    matches.append(v)
                else:
                    discrepancies.append({
                        "source": v["source"],
                        "value": v["value"],
                        "difference_percent": round(diff_pct, 2)
                    })
            
            if not discrepancies:
                # All sources agree
                confidence = min(0.95, 0.7 + (0.05 * len(matches)))
                return {
                    "claim": claim,
                    "verified": True,
                    "confidence": round(confidence, 2),
                    "consensus_value": base_value,
                    "sources_agreeing": len(values),
                    "sources": [v["source"] for v in values],
                    "status": "success"
                }
            else:
                # Some sources disagree
                return {
                    "claim": claim,
                    "verified": False,
                    "confidence": 0.5,
                    "consensus_value": base_value,
                    "sources_agreeing": len(matches) + 1,
                    "sources_disagreeing": len(discrepancies),
                    "discrepancies": discrepancies,
                    "note": "Sources disagree by more than 5%",
                    "status": "conflict"
                }
        else:
            # Text/string comparison
            unique_values = set(str(v["value"]).strip().lower() for v in values)
            if len(unique_values) == 1:
                return {
                    "claim": claim,
                    "verified": True,
                    "confidence": 0.9,
                    "consensus_value": values[0]["value"],
                    "sources_agreeing": len(values),
                    "status": "success"
                }
            else:
                return {
                    "claim": claim,
                    "verified": False,
                    "confidence": 0.4,
                    "conflicting_values": list(unique_values),
                    "sources": [v["source"] for v in values],
                    "status": "conflict"
                }
                
    except Exception as e:
        return {
            "claim": claim,
            "verified": False,
            "confidence": 0.0,
            "error": str(e),
            "status": "failed"
        }


# Test when run directly
if __name__ == "__main__":
    print("🔍 Testing fact_checker tool...")
    print("=" * 50)
    
    # Test 1: Sources agree
    print("\n✅ Test 1: Sources agree")
    result = fact_check(
        claim="Microsoft revenue was $245B in 2024",
        sources=[
            {"value": 245000000000, "source_name": "SEC 10-K", "reliability_tier": 1},
            {"value": 245100000000, "source_name": "Financial API", "reliability_tier": 2},
            {"value": 245000000000, "source_name": "Earnings Call", "reliability_tier": 3}
        ]
    )
    print(f"   Verified: {result['verified']}")
    print(f"   Confidence: {result['confidence']}")
    print(f"   Status: {result['status']}")
    
    # Test 2: Sources disagree
    print("\n⚠️ Test 2: Sources disagree")
    result = fact_check(
        claim="Microsoft revenue was $245B in 2024",
        sources=[
            {"value": 245000000000, "source_name": "SEC 10-K", "reliability_tier": 1},
            {"value": 180000000000, "source_name": "Unreliable Blog", "reliability_tier": 4}
        ]
    )
    print(f"   Verified: {result['verified']}")
    print(f"   Confidence: {result['confidence']}")
    print(f"   Status: {result['status']}")
    if result.get('discrepancies'):
        print(f"   Discrepancies: {result['discrepancies']}")
    
    # Test 3: Insufficient sources
    print("\n⚠️ Test 3: Only one source")
    result = fact_check(
        claim="Microsoft has 228,000 employees",
        sources=[
            {"value": 228000, "source_name": "yfinance", "reliability_tier": 2}
        ]
    )
    print(f"   Verified: {result['verified']}")
    print(f"   Confidence: {result['confidence']}")
    print(f"   Status: {result['status']}")