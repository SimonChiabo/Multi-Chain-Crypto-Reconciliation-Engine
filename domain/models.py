from datetime import datetime
from decimal import Decimal, getcontext
from enum import Enum
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

# Strict compliance: Financial precision 28
getcontext().prec = 28

class TransactionType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    TRANSFER_IN = "TRANSFER_IN"
    TRANSFER_OUT = "TRANSFER_OUT"

class Asset(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    asset_id: str
    symbol: str
    name: str
    decimals: int = 18  # Default for most Ethereum/EVM tokens

class Transaction(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    id: str
    timestamp: datetime
    type: TransactionType
    asset_id: str
    amount: Decimal = Field(..., gt=0)
    price: Decimal = Field(default=Decimal("0"), ge=0)  # Price in base currency (e.g., USD)
    fee: Decimal = Field(default=Decimal("0"), ge=0)
    fee_asset_id: Optional[str] = None
    
    @property
    def total_cost(self) -> Decimal:
        """Total cost including fees for BUYS, or total proceeds for SELLS."""
        if self.type == TransactionType.BUY:
            return (self.amount * self.price) + self.fee
        return (self.amount * self.price) - self.fee

class Position(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    asset_id: str
    total_amount: Decimal = Decimal("0")
    cost_basis: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")

class Lot(BaseModel):
    """Internal representation of a purchased batch for cost-basis logic."""
    model_config = ConfigDict(frozen=True)
    
    transaction_id: str
    timestamp: datetime
    remaining_amount: Decimal
    unit_cost: Decimal  # price + (fee/amount)

class AuditRecord(BaseModel):
    """Audit trail entry linking a sale chunk to a specific purchase lot."""
    model_config = ConfigDict(frozen=True)
    
    asset_id: str
    buy_tx_id: str
    sell_tx_id: str
    amount: Decimal
    buy_price: Decimal  # unit cost (including fees)
    sell_price: Decimal # unit revenue (minus fees)
    realized_pnl: Decimal
    timestamp: datetime
