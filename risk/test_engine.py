"""
risk/test_engine.py: Rigorous Unit Tests for Capital Preservation Engine.
Verifies that all circuit breakers and boundary invariants trigger with mathematical certainty.
"""
import unittest
from risk.engine import Proposal, check_proposal, RISK_PER_TRADE, MAX_DAILY_LOSS, MIN_REWARD_RATIO


class TestRiskEngine(unittest.TestCase):
    def setUp(self):
        self.equity = 10000.0  # $10,000 account equity

    def test_approved_long_proposal(self):
        # Entry 100,000, Stop 98,000 (risk = 2000), Target 104,000 (reward = 4000, R:R = 2.0x)
        p = Proposal(symbol="BTC/USDT", side="buy", entry=100000.0, stop=98000.0, target=104000.0)
        qty, status = check_proposal(p, self.equity, current_exposure=0.0, open_positions=0, pnl_today=0.0)
        self.assertTrue(status.startswith("APPROVED"))
        # Expected risk dollars = $10,000 * 0.005 = $50
        # Qty = $50 / $2,000 = 0.025 BTC
        self.assertAlmostEqual(qty, 0.025, places=4)

    def test_rejected_insufficient_reward_ratio(self):
        # Entry 100,000, Stop 98,000 (risk = 2000), Target 102,000 (reward = 2000, R:R = 1.0x < 1.5x)
        p = Proposal(symbol="BTC/USDT", side="buy", entry=100000.0, stop=98000.0, target=102000.0)
        qty, status = check_proposal(p, self.equity, current_exposure=0.0, open_positions=0, pnl_today=0.0)
        self.assertEqual(qty, 0.0)
        self.assertIn("REJECT: Reward/risk ratio", status)

    def test_rejected_daily_loss_circuit_breaker(self):
        # Already down $250 today (-2.5% of $10,000, exceeds -2.0% limit)
        p = Proposal(symbol="BTC/USDT", side="buy", entry=100000.0, stop=98000.0, target=104000.0)
        qty, status = check_proposal(p, self.equity, current_exposure=0.0, open_positions=0, pnl_today=-250.0)
        self.assertEqual(qty, 0.0)
        self.assertIn("REJECT: Daily loss limit hit", status)

    def test_rejected_max_positions_cap(self):
        p = Proposal(symbol="BTC/USDT", side="buy", entry=100000.0, stop=98000.0, target=104000.0)
        qty, status = check_proposal(p, self.equity, current_exposure=2000.0, open_positions=5, pnl_today=0.0)
        self.assertEqual(qty, 0.0)
        self.assertIn("REJECT: Maximum position cap reached", status)

    def test_rejected_inverted_stop_target(self):
        # Buy order with stop above entry (nonsense order)
        p = Proposal(symbol="BTC/USDT", side="buy", entry=100000.0, stop=105000.0, target=95000.0)
        qty, status = check_proposal(p, self.equity, current_exposure=0.0, open_positions=0, pnl_today=0.0)
        self.assertEqual(qty, 0.0)
        self.assertIn("REJECT: Invalid stop/target orientation", status)


if __name__ == "__main__":
    unittest.main()
