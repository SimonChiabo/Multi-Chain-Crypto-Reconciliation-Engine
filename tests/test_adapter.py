import pytest
from unittest.mock import AsyncMock, patch
from decimal import Decimal
from datetime import datetime
from infrastructure.ccxt_adapter import CCXTExchangeAdapter
from domain.models import TransactionType

@pytest.mark.asyncio
async def test_normalization_and_unification():
    # Mock data from CCXT
    mock_trade = {
        'id': 'trade_123',
        'timestamp': 1672531200000, # 2023-01-01
        'side': 'buy',
        'symbol': 'BTC/USDT',
        'amount': 0.5,
        'price': 20000.0,
        'fee': {'cost': 10.0, 'currency': 'USDT'}
    }
    
    mock_deposit = {
        'id': 'dep_456',
        'timestamp': 1672617600000, # 2023-01-02
        'currency': 'BTC',
        'amount': 1.0,
        'fee': {'cost': 0.0}
    }

    # Initialize adapter with mock
    with patch('ccxt.async_support.binance') as mock_binance:
        instance = mock_binance.return_value
        instance.fetch_my_trades = AsyncMock(return_value=[mock_trade])
        instance.fetch_deposits = AsyncMock(return_value=[mock_deposit])
        instance.fetch_withdrawals = AsyncMock(return_value=[])
        instance.has = {'fetchMyTrades': True, 'fetchDeposits': True, 'fetchWithdrawals': True}
        instance.close = AsyncMock()

        adapter = CCXTExchangeAdapter("binance", "key", "secret")
        # We don't want to close the client inside the test if we're mocking the instance
        # but the adapter does it in finally.
        
        history = await adapter.fetch_unified_history("BTC/USDT")
        
        assert len(history) == 2
        # Trade should be first (sorted by timestamp)
        assert history[0].id == 'trade_123'
        assert history[0].type == TransactionType.BUY
        assert history[0].amount == Decimal("0.5")
        assert history[0].price == Decimal("20000.0")
        
        # Deposit should be second
        assert history[1].id == 'dep_456'
        assert history[1].type == TransactionType.TRANSFER_IN
        assert history[1].amount == Decimal("1.0")
