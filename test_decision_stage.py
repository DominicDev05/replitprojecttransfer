import asyncio
import logging
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

from decision_stage import DecisionStage

async def test_with_real_tokens():
    """Test the decision stage with some real token examples"""
    
    # Real token data from our system (Woolly token example)
    woolly_token = {
        "symbol": "Woolly",
        "name": "New X Crypto Account",
        "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
        "price": 0.000000594813,
        "market_cap": 594813,
        "volume_5m": 2554.13,
        "volume_24h": 67582.21,
        "age": 48.5,  # hours
        "price_history": [
            {"timestamp": 1714583981, "price": 0.000000457623},
            {"timestamp": 1714587581, "price": 0.000000498241},
            {"timestamp": 1714591181, "price": 0.000000521894},
            {"timestamp": 1714594781, "price": 0.000000554762},
            {"timestamp": 1714598381, "price": 0.000000594813}
        ],
        "security": {"passed": True},
        "social": {
            "passed": True,
            "score": 85,
            "twitter": {
                "total_mentions": 40,
                "unique_accounts": 15,
                "engagement_rate": 9.5,
                "followers_count": 2680,
                "tweets_count": 294,
                "is_trending": True,
                "trend_score": 85,
                "mentions_growth": 150,
                "engagement_growth": 120,
                "positive_percent": 65,
                "negative_percent": 15,
                "neutral_percent": 20
            }
        }
    }
    
    # Fair token example
    fair_token = {
        "symbol": "Fair",
        "name": "Solana World's Fair",
        "address": "DtseT8DBUusEQqbbLz3RVmDjsmTTQB3b4M7KUi3RhduR",
        "price": 0.000000594681,
        "market_cap": 594681,
        "volume_5m": 10888.72,
        "volume_24h": 124632.12,
        "age": 0.1,  # Just launched
        "price_history": [
            {"timestamp": 1714583981, "price": 0.000000521894},
            {"timestamp": 1714587581, "price": 0.000000554762},
            {"timestamp": 1714591181, "price": 0.000000567912},
            {"timestamp": 1714594781, "price": 0.000000582341},
            {"timestamp": 1714598381, "price": 0.000000594681}
        ],
        "security": {"passed": True},
        "social": {
            "passed": True,
            "score": 65,
            "twitter": {
                "total_mentions": 25,
                "unique_accounts": 10,
                "engagement_rate": 7.2,
                "followers_count": 1200,
                "tweets_count": 150,
                "is_trending": False,
                "trend_score": 35,
                "mentions_growth": 80,
                "engagement_growth": 60,
                "positive_percent": 55,
                "negative_percent": 20,
                "neutral_percent": 25
            }
        }
    }
    
    # Lower quality token example
    imt_token = {
        "symbol": "IMT",
        "name": "INTERNET MONEY THINGYS",
        "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
        "price": 0.000000214016,
        "market_cap": 214016,
        "volume_5m": 0.0,
        "volume_24h": 176.24,
        "age": 12.7,  # hours
        "price_history": [
            {"timestamp": 1714583981, "price": 0.000000232450},
            {"timestamp": 1714587581, "price": 0.000000224810},
            {"timestamp": 1714591181, "price": 0.000000218520},
            {"timestamp": 1714594781, "price": 0.000000215640},
            {"timestamp": 1714598381, "price": 0.000000214016}
        ],
        "security": {"passed": True},
        "social": {
            "passed": True,
            "score": 40,
            "twitter": {
                "total_mentions": 8,
                "unique_accounts": 4,
                "engagement_rate": 2.8,
                "followers_count": 350,
                "tweets_count": 45,
                "is_trending": False,
                "trend_score": 10,
                "mentions_growth": 15,
                "engagement_growth": 10,
                "positive_percent": 30,
                "negative_percent": 25,
                "neutral_percent": 45
            }
        }
    }
    
    # List of tokens to test
    test_tokens = [woolly_token, fair_token, imt_token]
    
    # Initialize the decision stage
    decision_stage = DecisionStage(min_decision_score=65)
    
    # Process the tokens
    print("\n=== RUNNING DECISION STAGE TESTS ===\n")
    result = await decision_stage.process_tokens(test_tokens)
    
    # Print results
    print(f"\n=== DECISION STAGE RESULTS ===")
    print(f"Passed: {len(result['passed'])} tokens")
    print(f"Rejected: {len(result['rejected'])} tokens")
    
    # Show detailed results for passed tokens
    if result['passed']:
        print("\n--- PASSED TOKENS: ---")
        for token in result['passed']:
            decision = token.get('decision', {})
            print(f"\n• {token['symbol']} ({token['name']})")
            print(f"  Decision Score: {decision.get('decision_score', 0):.2f}/100")
            print(f"  Success Probability: {decision.get('success_probability', 0):.2%}")
            print(f"  Social Score: {decision.get('social_score', 0):.2f}/100")
            print(f"  Price Score: {decision.get('price_score', 0):.2f}/100")
            print(f"  Sentiment Score: {decision.get('sentiment_score', 0):.2f}/100")
            
            if decision.get('price_targets'):
                targets = decision.get('price_targets', {})
                print(f"  Price Targets:")
                print(f"    Entry: ${targets.get('entry_price', 0):.8f}")
                print(f"    Target 1: ${targets.get('target_1', 0):.8f} (+{((targets.get('target_1', 0) / targets.get('entry_price', 1)) - 1) * 100:.0f}%)")
                print(f"    Target 2: ${targets.get('target_2', 0):.8f} (+{((targets.get('target_2', 0) / targets.get('entry_price', 1)) - 1) * 100:.0f}%)")
                print(f"    Target 3: ${targets.get('target_3', 0):.8f} (+{((targets.get('target_3', 0) / targets.get('entry_price', 1)) - 1) * 100:.0f}%)")
                print(f"    Stop Loss: ${targets.get('stop_loss', 0):.8f} (-{(1 - (targets.get('stop_loss', 0) / targets.get('entry_price', 1))) * 100:.0f}%)")
            
            print(f"  Decision Reason: {decision.get('reason', 'No reason provided')}")
    
    # Show why tokens were rejected
    if result['rejected']:
        print("\n--- REJECTED TOKENS: ---")
        for token in result['rejected']:
            decision = token.get('decision', {})
            print(f"\n• {token['symbol']} ({token['name']})")
            print(f"  Decision Score: {decision.get('decision_score', 0):.2f}/100 (minimum: 65)")
            if 'success_probability' in decision:
                print(f"  Success Probability: {decision.get('success_probability', 0):.2%}")
            print(f"  Rejection Reason: {decision.get('reason', 'No reason provided')}")
    
    # Test updating decision outcomes
    print("\n=== TESTING DECISION OUTCOME UPDATES ===")
    # Simulate some successful tokens
    successful_tokens = ["47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump"]  # Woolly token
    
    await decision_stage.update_decision_outcomes(test_tokens, successful_tokens)
    
    print("\n=== TEST COMPLETED ===")

if __name__ == "__main__":
    asyncio.run(test_with_real_tokens())