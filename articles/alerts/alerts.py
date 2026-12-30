"""One serial SQLite worker. No network calls. Run with Python 3.10+.
Timestamps are Unix seconds. The mock provider records acceptance, not delivery.
"""
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

SKU = "KEY-LIGHT-60-BI"  # fictional SKU for the exercise
TTL = 15 * 60

def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS watches(
        id TEXT PRIMARY KEY, account TEXT NOT NULL, sku TEXT NOT NULL, ceiling INTEGER,
        last_price INTEGER, last_time INTEGER, episode INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS routes(
        account TEXT, channel TEXT, destination TEXT, verified INTEGER, allowed INTEGER,
        available INTEGER, PRIMARY KEY(account,channel));
    CREATE TABLE IF NOT EXISTS outbox(
        watch TEXT REFERENCES watches(id), episode INTEGER, price INTEGER, observed INTEGER,
        state TEXT DEFAULT 'pending', channel TEXT, destination TEXT, receipt TEXT,
        PRIMARY KEY(watch,episode));
    """)
    return db

def setup(db, email_opt_in):
    with db:
        db.execute("INSERT INTO watches(id,account,sku,ceiling) VALUES('w42','acct7',?,15000)",(SKU,))
        db.executemany("INSERT INTO routes VALUES(?,?,?,?,?,?)", [
            ("acct7","chat","chat-81",1,1,1),
            ("acct7","email","owner@example.invalid",1,int(email_opt_in),1)])

def route(db, channel, *, available=None, allowed=None, verified=None):
    with db:
        db.execute("""UPDATE routes SET available=COALESCE(?,available),
                      allowed=COALESCE(?,allowed),verified=COALESCE(?,verified)
                      WHERE account='acct7' AND channel=?""",(available,allowed,verified,channel))

def observe(db, price, when, *, sku=SKU, currency="USD", condition="new",
            in_stock=True, seller="Studio Supply", complete=True):
    # Only feed an already resolved offer with a delivered total in cents.
    with db:
        db.execute("BEGIN IMMEDIATE")
        w = db.execute("SELECT * FROM watches WHERE id='w42'").fetchone()
        if (sku != w["sku"] or currency != "USD" or condition != "new"
            or seller != "Studio Supply" or in_stock is not True or complete is not True
            or type(price) is not int or price <= 0 or type(when) is not int
            or (w["last_time"] is not None and when <= w["last_time"])):
            return "ignored"
        hit = w["last_price"] is not None and w["last_price"] > w["ceiling"] >= price
        seq = w["episode"] + int(hit)
        db.execute("UPDATE watches SET last_price=?,last_time=?,episode=? WHERE id=?",
                   (price,when,seq,w["id"]))
        if price > w["ceiling"]:
            db.execute("UPDATE outbox SET state='cancelled' WHERE watch=? AND state='pending'",(w["id"],))
        if hit:
            db.execute("INSERT INTO outbox(watch,episode,price,observed) VALUES(?,?,?,?)",
                       (w["id"],seq,price,when))
        return "queued" if hit else "recorded"

class MockProvider:
    """Stands in for a provider that honours a stable key for the full test."""
    def __init__(self):
        self.accepted = {}
    def send(self, key, destination, text, *, lose_ack=False):
        old = self.accepted.setdefault(key,(destination,text,f"receipt-{len(self.accepted)+1}"))
        if old[:2] != (destination,text):
            raise ValueError("Payload changed for this key")
        if lose_ack:
            raise TimeoutError("Provider accepted but the response disappeared")
        return old[2]

def deliver(db, provider, now, *, lose_ack=False):
    """Single worker only. An ambiguous send requires reconciliation on its original route."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        e = db.execute("""SELECT o.*,w.account,w.sku FROM outbox o JOIN watches w ON w.id=o.watch
                          WHERE o.state='pending' ORDER BY observed LIMIT 1""").fetchone()
        if not e:
            return "idle"
        event = (e["watch"], e["episode"])
        if now < e["observed"]:
            return "clock_error"
        if now - e["observed"] >= TTL:
            db.execute("UPDATE outbox SET state='expired' WHERE watch=? AND episode=?",event)
            return "expired"
        r = db.execute("""SELECT * FROM routes WHERE account=? AND verified=1 AND allowed=1
                          AND available=1 ORDER BY CASE channel WHEN 'chat' THEN 0 ELSE 1 END LIMIT 1""",
                       (e["account"],)).fetchone()
        if r is None:
            return "held"
        # Commit the chosen route before external I/O. A crash here needs reconciliation.
        db.execute("""UPDATE outbox SET state='uncertain',channel=?,destination=?
                      WHERE watch=? AND episode=?""",(r["channel"],r["destination"],*event))
    key = f'{event[0]}/{event[1]}/{r["channel"]}'
    text = f'{e["sku"]} reached ${e["price"]/100:.2f} at t={e["observed"]}. Recheck before buying.'
    try:
        receipt = provider.send(key,r["destination"],text,lose_ack=lose_ack)
    except TimeoutError:
        return "uncertain"
    with db:
        db.execute("UPDATE outbox SET state='accepted',receipt=? WHERE watch=? AND episode=?",
                   (receipt,*event))
    return "accepted:" + r["channel"]

def reconcile(db, provider):
    # Simulate an authenticated status lookup. Never infer failure from a missing receipt.
    with db:
        for e in db.execute("SELECT * FROM outbox WHERE state='uncertain'").fetchall():
            key = f'{e["watch"]}/{e["episode"]}/{e["channel"]}'
            record = provider.accepted.get(key)
            if record and record[0] == e["destination"]:
                db.execute("UPDATE outbox SET state='accepted',receipt=? WHERE watch=? AND episode=?",
                           (record[2],e["watch"],e["episode"]))

def demo():
    with TemporaryDirectory() as d:
        path = Path(d)/"demo.sqlite"
        p = MockProvider()
        with closing(connect(path)) as db:
            setup(db, True)
            print("10:00  $169", observe(db,16900,0))
            route(db,"chat",available=0)
            print("10:05  $149", observe(db,14900,300),deliver(db,p,300))
        with closing(connect(path)) as db:
            print("10:08  $147",observe(db,14700,480),deliver(db,p,480))
            route(db,"chat",available=1)
            print("10:10  chat restored",deliver(db,p,600))
            print("10:20  $155",observe(db,15500,1200))
            print("10:30  $148",observe(db,14800,1800),deliver(db,p,1800))
            print("Accepted keys", list(p.accepted))

class Alerts(unittest.TestCase):
    def setUp(self):
        self.db=connect(":memory:")
        self.addCleanup(self.db.close)
        self.p=MockProvider()
        setup(self.db,True)
        observe(self.db,16900,0)
        route(self.db,"chat",available=0)
    def drop(self):
        self.assertEqual(observe(self.db,14900,300),"queued")
    def send(self,t=300,**kw):
        return deliver(self.db,self.p,t,**kw)
    def test_fallback_and_rearm(self):
        self.drop()
        self.assertEqual(self.send(),"accepted:email")
        route(self.db,"chat",available=1)
        observe(self.db,14700,480)
        self.assertEqual(self.send(600),"idle")
        observe(self.db,15500,1200)
        observe(self.db,14800,1800)
        self.assertEqual(self.send(1800),"accepted:chat")
        self.assertEqual(list(self.p.accepted),["w42/1/email","w42/2/chat"])
    def test_no_consent(self):
        route(self.db,"email",allowed=0)
        self.drop()
        self.assertEqual(self.send(),"held")
        self.assertFalse(self.p.accepted)
        route(self.db,"chat",available=1)
        self.assertEqual(self.send(350),"accepted:chat")
    def test_revoke_after_drop(self):
        self.drop()
        route(self.db,"email",allowed=0)
        self.assertEqual(self.send(),"held")
    def test_unverified(self):
        self.drop()
        route(self.db,"email",verified=0)
        self.assertEqual(self.send(),"held")
    def test_timeout_does_not_cross_channels(self):
        route(self.db,"chat",available=1)
        self.drop()
        self.assertEqual(self.send(lose_ack=True),"uncertain")
        route(self.db,"chat",available=0)
        self.assertEqual(self.send(305),"idle")
        reconcile(self.db,self.p)
        self.assertEqual(self.db.execute("SELECT state FROM outbox").fetchone()[0],"accepted")
        self.assertEqual(len(self.p.accepted),1)
    def test_expiry(self):
        self.drop()
        self.assertEqual(self.send(1200),"expired")
    def test_rebound_cancels_pending(self):
        self.drop()
        observe(self.db,15100,320)
        self.assertEqual(self.send(320),"idle")
    def test_offer_mismatch(self):
        for kw in [{"currency":"GBP"},{"sku":"other"},{"condition":"used"},
                   {"in_stock":False},{"seller":"other"},{"complete":False}]:
            self.assertEqual(observe(self.db,14000,100,**kw),"ignored")
        self.assertEqual(self.send(),"idle")
    def test_old_observation(self):
        self.drop()
        self.assertEqual(observe(self.db,17500,120),"ignored")
        self.assertEqual(observe(self.db,14900,300),"ignored")
        self.assertEqual(observe(self.db,14500,360),"recorded")
    def test_equal_to_threshold(self):
        self.assertEqual(observe(self.db,15000,300),"queued")
    def test_transaction_rolls_back(self):
        with self.db:
            self.db.execute("""CREATE TRIGGER fail BEFORE INSERT ON outbox
                                 BEGIN SELECT RAISE(ABORT,'interrupted'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            observe(self.db,14900,300)
        self.assertEqual(tuple(self.db.execute("SELECT last_price,episode FROM watches").fetchone()),(16900,0))

if __name__ == "__main__":
    demo()
    unittest.main(verbosity=2)
