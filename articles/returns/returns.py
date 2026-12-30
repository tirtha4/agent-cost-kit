"""Narrow U.S. Best Buy holiday 2026 teaching example. Python 3.10+.
Answers timing questions only. Never authorizes a refund or return.
"""
from dataclasses import dataclass, replace
from datetime import date, timedelta
import unittest

VERSION = "best-buy-us-holiday-2026-12-29"
@dataclass(frozen=True)
class Order:
    # Populate from an authorized order service. None means unknown.
    purchase: date | None = None
    received: date | None = None
    seller: str | None = None   # direct (sold AND shipped by Best Buy), marketplace, other
    item: str | None = None     # eligible (ordinary headphones), final_sale, other
    tier: str | None = None     # standard, plus, total, or None
    conflict: bool = False
    version: str = VERSION

def decide(order: Order, visit: date | None = None) -> tuple[str, str]:
    """No visit means the customer wants an exact deadline.
    With a visit, the customer only asks whether that day is in the window.
    """
    o = order
    if o.conflict or o.version != VERSION:
        return "HANDOFF", "policy_conflict_or_version"
    if o.purchase is None:
        return "ASK", "purchase_date"
    if not date(2026, 10, 30) <= o.purchase <= date(2026, 12, 31):
        return "HANDOFF", "different_season"
    if o.seller is None:
        return "ASK", "sold_and_shipped_by"
    if o.seller != "direct":
        return "HANDOFF", "seller_terms"
    if o.item is None:
        return "ASK", "item_and_exclusions"
    if o.item == "final_sale":
        return "STOP", "final_sale"
    if o.item != "eligible":
        return "HANDOFF", "unsupported_item"
    if o.tier not in (None, "standard", "plus", "total"):
        return "HANDOFF", "unknown_tier_code"
    if o.received is None:
        return "ASK", "date_received"
    if o.received < o.purchase or (visit and visit < o.received):
        return "HANDOFF", "check_dates"

    standard = date(2027, 1, 15)
    member = (date(2027, 1, 31) if o.purchase <= date(2026, 12, 3)
              else o.received + timedelta(days=59))
    deadlines = {"standard": standard, "plus": member, "total": member}
    candidates = set(deadlines.values()) if o.tier is None else {deadlines[o.tier]}
    if min(candidates) < o.received:
        return "HANDOFF", "late_receipt"
    answers = ({d.isoformat() for d in candidates} if visit is None
               else {"inside" if visit <= d else "outside" for d in candidates})
    if len(answers) == 1:
        return "ANSWER", answers.pop()
    return "ASK", "plus_or_total_on_this_order"

# Test fixtures explicitly scope a U.S. direct, eligible purchase.
base = Order(date(2026, 11, 27), date(2026, 11, 27), "direct", "eligible")
jan = lambda d: date(2027, 1, d)
dec = lambda d: date(2026, 12, d)
cases = [
    ("last day unknown", {}, None, ("ASK", "plus_or_total_on_this_order")),
    ("standard", {"tier":"standard"}, None, ("ANSWER","2027-01-15")),
    ("plus", {"tier":"plus"}, None, ("ANSWER","2027-01-31")),
    ("total", {"tier":"total"}, None, ("ANSWER","2027-01-31")),
    ("early visit", {}, jan(10), ("ANSWER","inside")),
    ("standard last day", {}, jan(15), ("ANSWER","inside")),
    ("first split day", {}, jan(16), ("ASK","plus_or_total_on_this_order")),
    ("late visit", {}, jan(20), ("ASK","plus_or_total_on_this_order")),
    ("member last day", {"tier":"total"}, jan(31), ("ANSWER","inside")),
    ("both windows over", {}, date(2027,2,1), ("ANSWER","outside")),
    ("missing seller", {"seller":None}, None, ("ASK","sold_and_shipped_by")),
    ("marketplace member", {"seller":"marketplace","tier":"plus"}, None, ("HANDOFF","seller_terms")),
    ("final sale", {"item":"final_sale"}, None, ("STOP","final_sale")),
    ("holiday decor", {"item":"decor"}, None, ("HANDOFF","unsupported_item")),
    ("conflict", {"conflict":True,"tier":"total"}, None, ("HANDOFF","policy_conflict_or_version")),
    ("unknown rule version", {"version":"2025"}, None, ("HANDOFF","policy_conflict_or_version")),
    ("December 3", {"purchase":dec(3),"received":dec(7),"tier":"plus"}, None, ("ANSWER","2027-01-31")),
    ("December 4", {"purchase":dec(4),"received":dec(7),"tier":"plus"}, None, ("ANSWER","2027-02-04")),
    ("missing receipt", {"purchase":dec(4),"received":None,"tier":"plus"}, None, ("ASK","date_received")),
    ("missing date", {"purchase":None}, None, ("ASK","purchase_date")),
    ("contradictory dates", {"received":date(2026,11,3)}, None, ("HANDOFF","check_dates")),
    ("wrong season", {"purchase":date(2026,10,29)}, None, ("HANDOFF","different_season")),
    ("unknown plan", {"tier":"business"}, None, ("HANDOFF","unknown_tier_code")),
    ("missing item", {"item":None}, None, ("ASK","item_and_exclusions")),
    ("very late arrival", {"received":date(2027,2,2)}, None, ("HANDOFF","late_receipt")),
]
class TestReturns(unittest.TestCase):
    pass

def make_test(changes, visit, expected):
    def test(self):
        self.assertEqual(decide(replace(base, **changes), visit), expected)
    return test
for i, (label, changes, visit, expected) in enumerate(cases):
    setattr(TestReturns, f"test_{i:02d}_" + label.replace(" ", "_"), make_test(changes, visit, expected))

if __name__ == "__main__":
    unittest.main(verbosity=2)
