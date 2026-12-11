"""Offline demonstration of reconciling an order after a lost acknowledgment."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


class MockExchange:
    def __init__(self, *, drop_ack=False, visible=True):
        self.drop_ack = drop_ack
        self.visible = visible
        self.orders = []

    def submit(self, client_id):
        # Intentionally no deduplication: every call creates a separate order.
        exchange_id = f"sim-{len(self.orders) + 1}"
        self.orders.append((client_id, exchange_id))
        if self.drop_ack:
            raise TimeoutError("Acknowledgment lost after acceptance")
        return exchange_id

    def lookup(self, client_id):
        if not self.visible:
            return None
        return next((eid for cid, eid in self.orders if cid == client_id), None)


class ExecutionClient:
    def __init__(self, db, exchange):
        self.db = db
        self.exchange = exchange
        with db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS intents (
                    client_id TEXT PRIMARY KEY,
                    exchange_id TEXT
                )
            """)

    def submit_once(self, client_id):
        # Only the caller that first records this intent may submit it.
        with self.db:
            inserted = self.db.execute(
                "INSERT INTO intents (client_id) VALUES (?) ON CONFLICT DO NOTHING",
                (client_id,),
            ).rowcount
        if not inserted:
            return self.reconcile(client_id)
        try:
            exchange_id = self.exchange.submit(client_id)
        except TimeoutError:
            return None
        return self._record_acceptance(client_id, exchange_id)

    def reconcile(self, client_id):
        row = self.db.execute(
            "SELECT exchange_id FROM intents WHERE client_id = ?", (client_id,)
        ).fetchone()
        if row is None:
            raise KeyError(client_id)
        if row[0] is not None:
            return row[0]
        exchange_id = self.exchange.lookup(client_id)
        if exchange_id is None:
            return None  # Missing is not proof of rejection. Don't resubmit.
        return self._record_acceptance(client_id, exchange_id)

    def _record_acceptance(self, client_id, exchange_id):
        with self.db:
            self.db.execute(
                "UPDATE intents SET exchange_id = ? WHERE client_id = ?",
                (exchange_id, client_id),
            )
        return exchange_id


def main():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "journal.sqlite"
        exchange = MockExchange(drop_ack=True)
        with closing(sqlite3.connect(path)) as db:
            submitted = ExecutionClient(db, exchange).submit_once("example-01")
        if submitted is not None:
            raise RuntimeError("Expected the acknowledgment to be lost")
        print("Submission: PENDING (acknowledgment lost)")
        with closing(sqlite3.connect(path)) as db:
            exchange_id = ExecutionClient(db, exchange).reconcile("example-01")
        if exchange_id != "sim-1" or len(exchange.orders) != 1:
            raise RuntimeError("Expected exactly one reconciled order")
        print(f"After restart: ACCEPTED ({exchange_id})")
        print(f"Exchange submit calls: {len(exchange.orders)}")


if __name__ == "__main__":
    main()
