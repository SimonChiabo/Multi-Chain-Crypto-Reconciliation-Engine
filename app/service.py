from typing import Dict, List
from .ports import ExchangePort, ReportExporter
from domain.engine import ReconciliationEngine
from domain.models import Position

class ReconciliationApplicationService:
    """
    Application Service (Use Case) that orchestrates the reconciliation process.
    """

    def __init__(self, exchange_adapter: ExchangePort, engine: ReconciliationEngine, reporter: ReportExporter = None):
        self.exchange_adapter = exchange_adapter
        self.engine = engine
        self.reporter = reporter

    async def reconcile_exchange(self, symbol: str, export_filename: str = None) -> Dict[str, Position]:
        """
        1. Fetch unified history from infrastructure.
        2. Process history using domain engine.
        3. (Optional) Export report.
        4. Return final positions.
        """
        # Data Ingestion
        history = await self.exchange_adapter.fetch_unified_history(symbol)
        
        # Logic Processing
        positions = self.engine.process_history(history)
        
        # Optional Reporting
        if self.reporter and export_filename:
            self.reporter.export_report(positions, self.engine.audit_trail, export_filename)
        
        return positions
