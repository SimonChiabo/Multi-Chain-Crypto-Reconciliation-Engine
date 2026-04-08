from abc import ABC, abstractmethod
from typing import List, Dict
from domain.models import Transaction, Position, AuditRecord

class ExchangePort(ABC):
    """
    Port for exchange interaction (Application Layer).
    Infrastructure adapters must implement this.
    """

    @abstractmethod
    async def fetch_unified_history(self, symbol: str) -> List[Transaction]:
        """Fetch trades and transfers, returning normalized domain objects."""
        pass

class ReportExporter(ABC):
    """
    Port for exporting reconciliation results (Application Layer).
    """

    @abstractmethod
    def export_report(self, positions: Dict[str, Position], audit_trail: List[AuditRecord], filename: str):
        """Generates an audit-ready report."""
        pass
