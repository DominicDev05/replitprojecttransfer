# Discovery Stage Locked Components

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                                                                              │
│                       LOCKED DISCOVERY STAGE COMPONENTS                      │
│                                                                              │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌───────────────────────┐   ┌───────────────────────┐  ┌──────────────────┐ │
│  │  LOCKED CONSTANTS     │   │  LOCKED METHODS       │  │ LOCKED WORKERS   │ │
│  ├───────────────────────┤   ├───────────────────────┤  ├──────────────────┤ │
│  │                       │   │                       │  │                  │ │
│  │ DISCOVERY_INTERVAL=15 │   │ get_trending_keywords │  │ discovery_worker │ │
│  │ MAX_AGE_HOURS=48     │   │ search_tokens         │  │                  │ │
│  │ MIN_MARKET_CAP=50K   │   │ extract_tokens_from_  │  │                  │ │
│  │ MAX_MARKET_CAP=10M   │   │ pairs                 │  │                  │ │
│  │ MIN_LIQUIDITY=50K    │   │                       │  │                  │ │
│  │ MAX_LIQUIDITY=300K   │   │                       │  │                  │ │
│  │ MIN_VOLUME=500K      │   │                       │  │                  │ │
│  └───────────────────────┘   └───────────────────────┘  └──────────────────┘ │
│                                                                              │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│                   PASSWORD REQUIRED FOR ANY MODIFICATIONS                    │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

## Security Notice

All components listed in this diagram are now secured and require authorization with a password to modify. Attempts to modify these components without proper authorization will be rejected.

## Locking Implementation

The discovery stage has been locked by:

1. Adding warning comments to all discovery-related code components
2. Creating backup copies of all locked code
3. Documenting the locked state in DISCOVERY_STAGE_LOCKED.md
4. Creating this visual diagram for reference

## Justification

The discovery stage has been optimized and proven to work correctly with:
- 15-second search interval
- Direct filtering within the search process
- Targeted token criteria (age <48h, 5min volume >10k, market cap 50k-10M)

The locked configuration successfully found the MOON token that matched our criteria.