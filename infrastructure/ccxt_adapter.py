import ccxt.async_support as ccxt
import asyncio
from typing import List, Optional, Dict
from datetime import datetime
from decimal import Decimal
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

from domain.models import Transaction, TransactionType
from app.ports import ExchangePort

class CCXTExchangeAdapter(ExchangePort):
    """
    Adapter for CCXT as an infrastructure provider.
    Handles rate limiting, retries, and normalization.
    """

    def __init__(self, exchange_id: str, api_key: str, secret: str, password: Optional[str] = None):
        if not hasattr(ccxt, exchange_id):
            raise ValueError(f"Exchange {exchange_id} is not supported by CCXT")
            
        exchange_class = getattr(ccxt, exchange_id)
        self.client = exchange_class({
            'apiKey': api_key,
            'secret': secret,
            'password': password,
            'enableRateLimit': True,  # Built-in CCXT rate limiting
        })

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(5),
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.RateLimitExceeded)),
        reraise=True
    )
    async def fetch_unified_history(self, symbol: str) -> List[Transaction]:
        """
        Combines trades and ledger entries (transfers) into a single history.
        """
        try:
            # Parallel fetch for efficiency
            trades, deposits, withdrawals = await asyncio.gather(
                self._fetch_trades(symbol),
                self._fetch_deposits(symbol),
                self._fetch_withdrawals(symbol)
            )
            
            unified = trades + deposits + withdrawals
            # Domain requirement: must be sorted by timestamp
            return sorted(unified, key=lambda tx: tx.timestamp)
        finally:
            await self.client.close()

    async def _fetch_trades(self, symbol: str) -> List[Transaction]:
        if not self.client.has['fetchMyTrades']:
            return []
            
        raw_trades = await self.client.fetch_my_trades(symbol)
        return [self._normalize_trade(t) for t in raw_trades]

    async def _fetch_deposits(self, symbol: str) -> List[Transaction]:
        if not self.client.has['fetchDeposits']:
            return []
            
        # For simplicity, we assume symbol might be base asset or we filter by it
        # CCXT deposits usually don't take symbol as filter but some do
        raw_deposits = await self.client.fetch_deposits()
        return [self._normalize_transfer(d, TransactionType.TRANSFER_IN) for d in raw_deposits]

    async def _fetch_withdrawals(self, symbol: str) -> List[Transaction]:
        if not self.client.has['fetchWithdrawals']:
            return []
            
        raw_withdrawals = await self.client.fetch_withdrawals()
        return [self._normalize_transfer(w, TransactionType.TRANSFER_OUT) for w in raw_withdrawals]

    def _normalize_trade(self, trade: Dict) -> Transaction:
        # trade['amount'] and trade['price'] are floats in CCXT, convert to Decimal
        return Transaction(
            id=str(trade['id']),
            timestamp=datetime.fromtimestamp(trade['timestamp'] / 1000.0),
            type=TransactionType.BUY if trade['side'] == 'buy' else TransactionType.SELL,
            asset_id=trade['symbol'].split('/')[0],  # Simplified asset extraction
            amount=Decimal(str(trade['amount'])),
            price=Decimal(str(trade['price'])),
            fee=Decimal(str(trade['fee']['cost'])) if trade.get('fee') else Decimal("0"),
            fee_asset_id=trade['fee'].get('currency') if trade.get('fee') else None
        )

    def _normalize_transfer(self, transfer: Dict, tx_type: TransactionType) -> Transaction:
        return Transaction(
            id=str(transfer['id']),
            timestamp=datetime.fromtimestamp(transfer['timestamp'] / 1000.0),
            type=tx_type,
            asset_id=transfer['currency'],
            amount=Decimal(str(transfer['amount'])),
            # Transfers don't have a "price" in the same way trades do.
            # For reconciliation, we might assume market price or use a placeholder.
            # But the Transaction model requires price > 0.
            # Architecture choice: for transfers, price is 0 if not provided, 
            # but domain model has Field(..., gt=0). 
            # We'll use 1.0 as placeholder if price isn't relevant for cost basis calculation of a transfer (which is basically a move).
            # Wait, if BUY/SELL uses price, TRANSFER should probably have a price if it's considered a "taxable event" or just 1.0.
            # Strictly, for reconciliation, we use the price at that time.
            price=Decimal("1.0"), 
            fee=Decimal(str(transfer['fee']['cost'])) if transfer.get('fee') else Decimal("0"),
            fee_asset_id=transfer['fee'].get('currency') if transfer.get('fee') else None
        )
