import asyncio
import os
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from infrastructure.ccxt_adapter import CCXTExchangeAdapter
from infrastructure.exporters import ExcelReportExporter
from app.service import ReconciliationApplicationService
from domain.engine import ReconciliationEngine, FIFOStrategy

console = Console()

async def main():
    console.print(Panel.fit("[bold blue]Multi-Chain Crypto Reconciliation Engine[/bold blue]\n[italic]Audit-Ready Financial Pipeline[/italic]", border_style="blue"))

    # 1. Setup Infrastructure
    api_key = os.getenv("EXCHANGE_API_KEY", "your_api_key")
    api_secret = os.getenv("EXCHANGE_API_SECRET", "your_api_secret")
    exchange_id = "binance"
    
    adapter = CCXTExchangeAdapter(exchange_id, api_key, api_secret)
    exporter = ExcelReportExporter()
    
    # 2. Setup Domain
    engine = ReconciliationEngine(strategy=FIFOStrategy())
    
    # 3. Setup Application Service
    service = ReconciliationApplicationService(
        exchange_adapter=adapter,
        engine=engine,
        reporter=exporter
    )
    
    symbol = "BTC/USDT"
    report_file = "Audit_Report_2026.xlsx"
    
    console.print(f"[*] Connecting to [bold]{exchange_id}[/bold] for [yellow]{symbol}[/yellow] history...")
    
    try:
        # In this demo, we use mocked history for visualization if keys are default
        if api_key == "your_api_key":
            console.print("[yellow]WARNING: No API keys found. Injecting sample history for demonstration.[/yellow]")
            from domain.models import Transaction, TransactionType
            from datetime import datetime, timedelta
            t1 = datetime.now() - timedelta(days=10)
            mock_history = [
                Transaction(id="b1", timestamp=t1, asset_id="BTC", type=TransactionType.BUY, amount=0.5, price=20000, fee=10),
                Transaction(id="b2", timestamp=t1+timedelta(days=1), asset_id="BTC", type=TransactionType.BUY, amount=0.5, price=30000, fee=15),
                Transaction(id="s1", timestamp=t1+timedelta(days=2), asset_id="BTC", type=TransactionType.SELL, amount=0.7, price=40000, fee=20),
            ]
            # Manual processing to bypass adapter for demo
            positions = engine.process_history(mock_history)
            exporter.export_report(positions, engine.audit_trail, report_file)
        else:
            positions = await service.reconcile_exchange(symbol, export_filename=report_file)
        
        # 4. CLI Visual Summary
        table = Table(title=f"Reconciliation Summary: {symbol}")
        table.add_column("Asset", style="cyan")
        table.add_column("Balance", justify="right")
        table.add_column("Avg Cost Basis", justify="right", style="green")
        table.add_column("Realized PnL", justify="right", style="bold magenta")

        for asset, pos in positions.items():
            table.add_row(
                asset,
                f"{pos.total_amount:.8f}",
                f"${pos.cost_basis:,.2f}",
                f"${pos.realized_pnl:,.2f}"
            )
        
        console.print(table)
        console.print(f"\n[bold green]SUCCESS:[/bold green] Financial report generated: [underline]{report_file}[/underline]")
        console.print(f"[dim]Total Audit Records: {len(engine.audit_trail)}[/dim]")

    except Exception as e:
        console.print(f"[bold red]CRITICAL ERROR:[/bold red] {e}")

if __name__ == "__main__":
    asyncio.run(main())
