import pytest
from decimal import Decimal, getcontext
from datetime import datetime, timedelta
from domain.models import Transaction, TransactionType, Asset
from domain.engine import ReconciliationEngine, FIFOStrategy, InsufficientInventoryError

# Configuration Global de Precisión
getcontext().prec = 28

def test_arithmetic_integrity_micro_transactions():
    """
    Validates that massive sums of tiny amounts don't lose precision.
    Simulates 10,000 micro-transactions of 1 Satoshi (10^-8).
    """
    engine = ReconciliationEngine()
    asset_id = "BTC-1"
    
    # Create 10,000 transactions of 0.00000001 BTC
    amount = Decimal("0.00000001")
    price = Decimal("50000")
    txns = [
        Transaction(
            id=f"tx-{i}",
            timestamp=datetime(2023, 1, 1) + timedelta(minutes=i),
            type=TransactionType.BUY,
            asset_id=asset_id,
            amount=amount,
            price=price,
            fee=Decimal("0")
        ) for i in range(10000)
    ]
    
    positions = engine.process_history(txns)
    
    # 10,000 * 10^-8 should be exactly 0.0001
    assert positions[asset_id].total_amount == Decimal("0.0001")
    # Cost basis should remain exactly 50,000
    assert positions[asset_id].cost_basis == Decimal("50000")

def test_fifo_pnl_complex_scenario():
    """
    Validates correct PnL calculation for 3 buys and 2 partial sales.
    Scenario:
    - B1: 1 BTC @ 50k, Fee 10
    - B2: 1 BTC @ 40k, Fee 5
    - B3: 1 BTC @ 30k, Fee 5
    - S1: 1.5 BTC @ 45k, Fee 15 (Consumes B1 fully, B2 partially)
    - S2: 0.5 BTC @ 50k, Fee 10 (Consumes B2 fully)
    """
    engine = ReconciliationEngine(strategy=FIFOStrategy())
    asset_id = "BTC"
    
    t1 = datetime(2023, 1, 1)
    txns = [
        # Buys
        Transaction(id="b1", timestamp=t1, asset_id=asset_id, type=TransactionType.BUY, amount=Decimal("1"), price=Decimal("50000"), fee=Decimal("10")),
        Transaction(id="b2", timestamp=t1+timedelta(days=1), asset_id=asset_id, type=TransactionType.BUY, amount=Decimal("1"), price=Decimal("40000"), fee=Decimal("5")),
        Transaction(id="b3", timestamp=t1+timedelta(days=2), asset_id=asset_id, type=TransactionType.BUY, amount=Decimal("1"), price=Decimal("30000"), fee=Decimal("5")),
        
        # Sales
        Transaction(id="s1", timestamp=t1+timedelta(days=3), asset_id=asset_id, type=TransactionType.SELL, amount=Decimal("1.5"), price=Decimal("45000"), fee=Decimal("15")),
        Transaction(id="s2", timestamp=t1+timedelta(days=4), asset_id=asset_id, type=TransactionType.SELL, amount=Decimal("0.5"), price=Decimal("50000"), fee=Decimal("10")),
    ]
    
    positions = engine.process_history(txns)
    pos = positions[asset_id]
    
    # Expected calculations (as analyzed in thought process):
    # Total PnL = 2460.0
    # Remaining = 1.0 BTC
    # Cost Basis = 30005.0
    
    assert pos.total_amount == Decimal("1.0")
    assert pos.realized_pnl == Decimal("2460")
    assert pos.cost_basis == Decimal("30005")

def test_negative_balance_error():
    """Validates that a sale exceeding inventory raises InsufficientInventoryError."""
    engine = ReconciliationEngine()
    asset_id = "ETH"
    
    txns = [
        Transaction(id="b1", timestamp=datetime.now(), asset_id=asset_id, type=TransactionType.BUY, amount=Decimal("1.0"), price=Decimal("2000"), fee=Decimal("0")),
        Transaction(id="s1", timestamp=datetime.now() + timedelta(hours=1), asset_id=asset_id, type=TransactionType.SELL, amount=Decimal("1.1"), price=Decimal("2500"), fee=Decimal("0")),
    ]
    
    with pytest.raises(InsufficientInventoryError):
        engine.process_history(txns)

def test_dust_handling():
    """Validates that tiny remainders (dust) are handled correctly."""
    engine = ReconciliationEngine()
    asset_id = "DUST"
    
    # Buy 1.0 and sell slightly less (difference > Epsilon)
    txns = [
        Transaction(id="b1", timestamp=datetime.now(), asset_id=asset_id, type=TransactionType.BUY, amount=Decimal("1.0"), price=Decimal("100"), fee=Decimal("0")),
        Transaction(id="s1", timestamp=datetime.now() + timedelta(hours=1), asset_id=asset_id, type=TransactionType.SELL, amount=Decimal("0.9999"), price=Decimal("150"), fee=Decimal("0")),
    ]
    
    positions = engine.process_history(txns)
    assert positions[asset_id].total_amount == Decimal("0.0001")
    
    # Now sell almost all of the remainder, leaving "dust" below 1E-20
    # Current remaining: 0.0001
    # Sell: 0.00009999999999999999999999 (should leave tiny dust)
    txns.append(Transaction(id="s2", timestamp=datetime.now() + timedelta(hours=2), asset_id=asset_id, type=TransactionType.SELL, amount=Decimal("0.0001") - Decimal("1E-25"), price=Decimal("150"), fee=Decimal("0")))
    
    final_positions = engine.process_history(txns)
    # The remainder 1E-25 is < 1E-20, so it should be zeroed.
    assert final_positions[asset_id].total_amount == Decimal("0")
