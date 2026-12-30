"""Re-run the first price filter on the saved offers without making network calls."""
from decimal import Decimal
from pathlib import Path
import json

snapshot = json.loads(Path(__file__).with_name("offers.json").read_text(),parse_float=Decimal)
limit = Decimal("150")
counts = {"over":0,"unknown_shipping":0,"needs_verification":0}
for offer in snapshot["offers"]:
    price = Decimal(offer["extracted_price"])
    if price > limit:
        result = "over"
    elif not offer["delivery"]:
        result = "unknown_shipping"
    else:
        # A search hit alone never verifies the exact offer and the delivered price.
        result = "needs_verification"
    counts[result] += 1
    print(offer["position"],offer["source"],f"${price:.2f}",result)
assert counts == {"over":9,"unknown_shipping":1,"needs_verification":0}
print("No confirmed delivered price within the $150 limit in these ten results.")
naive = [o["position"] for o in snapshot["offers"] if Decimal(o["extracted_price"]) <= limit]
print("Treating missing delivery as free would put these rows under budget:", naive)
assert naive == [1]
