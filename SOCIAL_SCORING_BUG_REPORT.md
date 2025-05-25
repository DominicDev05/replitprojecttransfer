# 🚨 CRITICAL BUG REPORT: Social Scoring Always Returns 50.0/100

## **Problem Summary**
Every token processed through social verification returns exactly **50.0/100** score, regardless of:
- Number of tweets found (0, 19, or more)
- Engagement levels
- Sentiment analysis results
- Token quality or social activity

## **Evidence from Logs**
```
2025-05-25 12:41:00,905 - social_verification - INFO - Social verification for President Doge: ❌ FAIL (Score: 50.0/100)
2025-05-25 12:41:06,732 - social_verification - INFO - Social verification for Frogger: ❌ FAIL (Score: 50.0/100)  
2025-05-25 12:42:09,801 - social_verification - INFO - Social verification for MAKE AM GREAT: ❌ FAIL (Score: 50.0/100)
```

**Note:** MAKE AM GREAT found 19 tweets but still scored exactly 50.0

## **Recent Token Test Cases**

### Healthcare Diagnostic Insights (HDI)
- **Security**: 3.0/10 (EXCELLENT - passed security)
- **Expected**: Should proceed to social verification
- **Current Status**: Processing social verification now

### Previous Cases
1. **President Doge ($PRE)**: 3.0/10 security → 50.0 social score
2. **Frogger**: 2.0/10 security → 50.0 social score  
3. **MAKE AM GREAT (MAG)**: Found 19 tweets → 50.0 social score

## **Code Analysis - Main Scoring Function**

### File: `social_verification.py` Lines 105-111
```python
# Calculate social score using weighted formula
# Volume (40%) + Engagement (40%) + Sentiment (20%)
volume_score = min(100, mention_count * 10)  # Scale mentions
engagement_score = min(100, engagement * 2) if engagement > 0 else 0  # Scale engagement properly
sentiment_score = sentiment

social_score = (volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2)
```

### File: `social_verification.py` Lines 252-270 (_analyze_tweets function)
```python
# Calculate metrics
mention_count = len(tweets)
avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 50
avg_engagement = total_engagement / mention_count if mention_count > 0 else 0

# Calculate social score components
volume_score = min(100, mention_count * 10)  # Scale mentions
engagement_score = min(100, avg_engagement * 2)  # Scale engagement
sentiment_score = avg_sentiment

return {
    "mention_count_24h": mention_count,
    "engagement_24h": total_engagement,
    "sentiment_score": round(avg_sentiment, 2),
    "momentum_score": volume_score,
    "viral_score": engagement_score,
    "unique_users": len(unique_users),
    "total_social_score": round((volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2), 2)
}
```

## **Suspected Issues**

### 1. **Duplicate Scoring Logic**
There are TWO different places calculating social scores:
- Line 111: `social_score = (volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2)`
- Line 269: `"total_social_score": round((volume_score * 0.4 + engagement_score * 0.4 + sentiment_score * 0.2), 2)`

### 2. **Data Flow Issue**
```python
# Line 101: Gets data from social_metrics
engagement = social_metrics.get("engagement_24h", 0)

# But social_metrics comes from _analyze_tweets which returns:
"engagement_24h": total_engagement  # This might be the issue
```

### 3. **Engagement Calculation Mismatch**
- Line 108: `engagement_score = min(100, engagement * 2)`
- Line 259: `engagement_score = min(100, avg_engagement * 2)`

**Different variables:** `engagement` vs `avg_engagement`

## **TweetScout API Status**
✅ **API Working Correctly**
- Successfully finding tweets (19 for MAKE AM GREAT)
- Proper parameter format: `"query": "token_name"`
- No API errors in logs

## **Debugging Steps Needed**

### 1. **Add Debug Logging**
```python
logger.info(f"🔍 DEBUG SCORES:")
logger.info(f"  mention_count: {mention_count}")
logger.info(f"  engagement: {engagement}")
logger.info(f"  sentiment: {sentiment}")
logger.info(f"  volume_score: {volume_score}")
logger.info(f"  engagement_score: {engagement_score}")
logger.info(f"  sentiment_score: {sentiment_score}")
logger.info(f"  FINAL social_score: {social_score}")
```

### 2. **Check Data Types**
Ensure all variables are numbers, not strings or None values.

### 3. **Verify Data Flow**
Check what `social_metrics.get("engagement_24h", 0)` actually returns.

## **Working System Components**
✅ Discovery (480+ tokens every 30 minutes)  
✅ Security verification (filtering to ≤4.0/10 risk)  
✅ TweetScout API integration (finding tweets)  
✅ Decision system (built and ready)  
❌ **Social scoring calculation** ← BUG HERE

## **Impact**
- **High-quality tokens** (3.0/10, 2.0/10 security) are being rejected
- **System cannot advance** to intelligent decision stage
- **No signals generated** despite finding good tokens

## **Next Steps**
1. Fix social scoring calculation bug
2. Test with Healthcare Diagnostic Insights (currently processing)
3. Verify complete pipeline with quality token
4. Generate first intelligent buy signal

---
**Report Generated**: 2025-05-25 12:44:30 UTC  
**System Status**: Social verification blocking all tokens at 50.0/100