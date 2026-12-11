import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from demo import ExecutionClient, MockExchange


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.journal = Path(directory.name) / "journal.sqlite"

    def connect(self, exchange):
        db = sqlite3.connect(self.journal)
        self.addCleanup(db.close)
        return db, ExecutionClient(db, exchange)

    def test_normal_ack_and_repeated_call(self):
        exchange = MockExchange()
        _, client = self.connect(exchange)
        self.assertEqual(client.submit_once("one"), "sim-1")
        self.assertEqual(client.submit_once("one"), "sim-1")
        self.assertEqual(exchange.orders, [("one", "sim-1")])

    def test_timeout_then_restart(self):
        exchange = MockExchange(drop_ack=True)
        db, client = self.connect(exchange)
        self.assertIsNone(client.submit_once("one"))
        db.close()
        _, restarted = self.connect(exchange)
        self.assertEqual(restarted.reconcile("one"), "sim-1")
        self.assertEqual(restarted.submit_once("one"), "sim-1")
        self.assertEqual(exchange.orders, [("one", "sim-1")])

    def test_lookup_missing_then_visible_never_retries_submit(self):
        exchange = MockExchange(drop_ack=True, visible=False)
        _, client = self.connect(exchange)
        self.assertIsNone(client.submit_once("one"))
        _, restarted = self.connect(exchange)
        self.assertIsNone(restarted.reconcile("one"))
        self.assertIsNone(restarted.submit_once("one"))
        exchange.visible = True
        self.assertEqual(restarted.reconcile("one"), "sim-1")
        self.assertEqual(exchange.orders, [("one", "sim-1")])
