"""Create a demo IPO through the admin API and print its id.

Usage:  python scripts/seed_ipo.py [base_url] [admin_key]
"""
import sys
from datetime import datetime, timedelta, timezone

import httpx

base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
admin_key = sys.argv[2] if len(sys.argv) > 2 else "dev-admin-key"

now = datetime.now(timezone.utc)
body = {
    "name": "Demo Technologies Ltd",
    "symbol": f"DEMO{int(now.timestamp()) % 100000}",
    "price_min": 90,
    "price_max": 100,
    "lot_size": 150,
    "max_lots": 13,
    "opens_at": (now - timedelta(hours=1)).isoformat(),
    "closes_at": (now + timedelta(days=7)).isoformat(),
}
response = httpx.post(f"{base_url}/admin/ipos", json=body, headers={"X-Admin-Key": admin_key})
response.raise_for_status()
print(response.json())
