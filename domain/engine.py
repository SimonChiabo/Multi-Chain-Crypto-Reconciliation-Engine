from abc import ABC, abstractmethod
from decimal import Decimal, getcontext
from typing import List, Dict, Tuple, Optional
from .models import Transaction, TransactionType, Lot, Position, AuditRecord

# Ensure decimal context
getcontext().prec = 28

# Define a dust threshold (crypto commonly handles up to 18 decimals)
DUST_EPSILON = Decimal("1E-20")

class InsufficientInventoryError(Exception):
    def __init__(self, asset_id: str, requested: Decimal, available: Decimal):
        self.asset_id = asset_id
        self.requested = requested
        self.available = available
        super().__init__(f"No available inventory for {asset_id} to sell {requested}. Available: {available}")

class CostBasisStrategy(ABC):
    @abstractmethod
    def process_transaction(
        self, 
        current_lots: List[Lot], 
        transaction: Transaction
    ) -> Tuple[List[Lot], Decimal, List[AuditRecord]]:
        """
        Returns (new_lots, realized_pnl, audit_segments)
        """
        pass

class FIFOStrategy(CostBasisStrategy):
    """First-In, First-Out Strategy."""

    def process_transaction(
        self, 
        current_lots: List[Lot], 
        transaction: Transaction
    ) -> Tuple[List[Lot], Decimal, List[AuditRecord]]:
        realized_pnl = Decimal("0")
        audit_segments = []
        remaining_to_sell = transaction.amount
        new_lots = sorted(current_lots, key=lambda l: l.timestamp) # Sort lots by time

        updated_lots = []
        
        # Unit revenue for this sale (including fees) handles precision
        txn_unit_revenue = (transaction.amount * transaction.price - transaction.fee) / transaction.amount

        for lot in new_lots:
            if remaining_to_sell <= 0:
                updated_lots.append(lot)
                continue

            # Amount to consume from this lot
            consume_from_this_lot = min(lot.remaining_amount, remaining_to_sell)
            
            pnl_segment = (txn_unit_revenue - lot.unit_cost) * consume_from_this_lot
            realized_pnl += pnl_segment
            
            # Create audit record
            audit_segments.append(AuditRecord(
                asset_id=transaction.asset_id,
                buy_tx_id=lot.transaction_id,
                sell_tx_id=transaction.id,
                amount=consume_from_this_lot,
                buy_price=lot.unit_cost,
                sell_price=txn_unit_revenue,
                realized_pnl=pnl_segment,
                timestamp=transaction.timestamp
            ))

            remaining_to_sell -= consume_from_this_lot
            
            # Update lot
            new_remaining = lot.remaining_amount - consume_from_this_lot
            if new_remaining > DUST_EPSILON:
                updated_lots.append(Lot(
                    transaction_id=lot.transaction_id,
                    timestamp=lot.timestamp,
                    remaining_amount=new_remaining,
                    unit_cost=lot.unit_cost
                ))

        if remaining_to_sell > DUST_EPSILON:
            available = sum(l.remaining_amount for l in current_lots)
            raise InsufficientInventoryError(transaction.asset_id, transaction.amount, available)

        return updated_lots, realized_pnl, audit_segments

class ReconciliationEngine:
    """Core engine for processing multi-chain crypto histories."""

    def __init__(self, strategy: CostBasisStrategy = FIFOStrategy()):
        self.strategy = strategy
        self._asset_inventories: Dict[str, List[Lot]] = {}
        self._realized_pnl: Dict[str, Decimal] = {}
        self.audit_trail: List[AuditRecord] = []

    def process_history(self, transactions: List[Transaction]) -> Dict[str, Position]:
        # Clear state for a fresh history run
        self._asset_inventories = {}
        self._realized_pnl = {}
        self.audit_trail = []
        
        # Hexagonal requirement: sort by timestamp to ensure deterministic execution
        sorted_txns = sorted(transactions, key=lambda t: t.timestamp)
        
        for txn in sorted_txns:
            if txn.asset_id not in self._asset_inventories:
                self._asset_inventories[txn.asset_id] = []
                self._realized_pnl[txn.asset_id] = Decimal("0")

            if txn.type in [TransactionType.BUY, TransactionType.TRANSFER_IN]:
                unit_cost = (txn.amount * txn.price + txn.fee) / txn.amount
                new_lot = Lot(
                    transaction_id=txn.id,
                    timestamp=txn.timestamp,
                    remaining_amount=txn.amount,
                    unit_cost=unit_cost
                )
                self._asset_inventories[txn.asset_id].append(new_lot)

            elif txn.type == TransactionType.SELL:
                new_lots, pnl, records = self.strategy.process_transaction(
                    self._asset_inventories[txn.asset_id], txn
                )
                self._asset_inventories[txn.asset_id] = new_lots
                self._realized_pnl[txn.asset_id] += pnl
                self.audit_trail.extend(records)

            elif txn.type == TransactionType.TRANSFER_OUT:
                # TRANSFER_OUT just removes lots without realizing PnL
                new_lots, _, _ = self.strategy.process_transaction(
                    self._asset_inventories[txn.asset_id], txn
                )
                self._asset_inventories[txn.asset_id] = new_lots

        # Compile final positions
        positions = {}
        for asset_id, lots in self._asset_inventories.items():
            total_remaining = sum(l.remaining_amount for l in lots)
            if total_remaining > 0:
                total_cost = sum(l.remaining_amount * l.unit_cost for l in lots)
                avg_cost = total_cost / total_remaining
            else:
                avg_cost = Decimal("0")

            positions[asset_id] = Position(
                asset_id=asset_id,
                total_amount=total_remaining,
                cost_basis=avg_cost,
                realized_pnl=self._realized_pnl.get(asset_id, Decimal("0"))
            )
        
        return positions
