#!/usr/bin/env python
"""Test data loading and dashboard response"""

import logging
logging.basicConfig(level=logging.DEBUG)

from utils.data_utils import get_processed_data, build_dashboard_response, DashboardFilters

print("\n" + "="*80)
print("Testing Data Loading Pipeline")
print("="*80 + "\n")

try:
    print("1️⃣  Loading processed data...")
    df = get_processed_data()
    print(f"   ✅ Loaded: {len(df)} rows, {len(df.columns)} columns")
    print(f"   Columns: {df.columns.tolist()}")
    
    print("\n2️⃣  Building dashboard response...")
    filters = DashboardFilters()
    response = build_dashboard_response(df)
    
    print(f"   ✅ Response keys: {list(response.keys())}")
    print(f"\n3️⃣  Dashboard Stats:")
    cards = response.get("cards", {})
    print(f"   - Total hospitals: {cards.get('total_hospitals')}")
    print(f"   - Total at risk: {cards.get('total_at_risk')}")
    print(f"   - Total exposure: {cards.get('total_exposure')}")
    print(f"   - Exposure at risk: {cards.get('exposure_at_risk')}%")
    
    table = response.get("table", [])
    print(f"\n4️⃣  Table Data:")
    print(f"   - Rows in table: {len(table)}")
    if table:
        print(f"   - First row: {table[0]}")
    
    print("\n" + "="*80)
    print("✅ ALL TESTS PASSED!")
    print("="*80)
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
