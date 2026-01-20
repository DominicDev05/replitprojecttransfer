#!/usr/bin/env python3
"""
Test script to verify the Lifetime P&D Gate works correctly.
Tests the gate with known tokens to ensure repeat P&D tokens are blocked.
"""

import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

from entry_gates import EntryGates


def test_entry_gates(token_address: str, token_name: str, token_age_minutes: int):
    """Test the full EntryGates._check_lifetime_pnd function"""
    print(f"\n{'='*60}")
    print(f"Testing Lifetime P&D Gate for: {token_name}")
    print(f"Address: {token_address}")
    print(f"{'='*60}")
    
    gates = EntryGates()
    token_data = {
        'name': token_name,
        'address': token_address,
        'token_age_minutes': token_age_minutes
    }
    
    passed, reason, data = gates._check_lifetime_pnd(token_address, token_data)
    
    print(f"  Passed: {passed}")
    print(f"  Reason: {reason or 'N/A'}")
    print(f"  Checked: {data.get('checked')}")
    print(f"  Candle Count: {data.get('candle_count', 'N/A')}")
    print(f"  Lifetime Pump: {data.get('lifetime_pump_pct', 0):+.1f}%")
    print(f"  Lifetime Dump: {data.get('lifetime_dump_pct', 0):+.1f}%")
    print(f"  Had P&D: {data.get('had_lifetime_pnd')}")
    if data.get('error'):
        print(f"  Error: {data.get('error')}")
    
    return passed, reason, data


def main():
    print("\n" + "="*70)
    print("  LIFETIME P&D GATE TEST SUITE")
    print("  Testing sync requests-based implementation")
    print("="*70)
    
    print("\n>>> Test 1: Token with known P&D history (PUMP Token)...")
    test_entry_gates(
        "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
        "Known P&D Token",
        200
    )
    
    print("\n>>> Test 2: Official Trump token (likely has P&D pattern)...")
    test_entry_gates(
        "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN",
        "Official Trump",
        400
    )
    
    print("\n>>> Test 3: New token (should pass - too young)...")
    passed, reason, data = test_entry_gates(
        "FakeAddressThatDoesNotExist12345",
        "New Token",
        15
    )
    print(f"  Expected: PASS (token too new) | Actual: {'PASS' if passed else 'BLOCK'}")
    
    print("\n>>> Test 4: Token with no address (should fail)...")
    gates = EntryGates()
    token_data = {'name': 'No Address Token', 'token_age_minutes': 100}
    passed, reason, data = gates._check_lifetime_pnd(None, token_data)
    print(f"  Passed: {passed}")
    print(f"  Reason: {reason or 'N/A'}")
    print(f"  Expected: BLOCK (no address) | Actual: {'PASS' if passed else 'BLOCK'}")
    
    print("\n" + "="*70)
    print("  TEST SUITE COMPLETE")
    print("="*70)


if __name__ == "__main__":
    main()
