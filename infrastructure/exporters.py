import pandas as pd
from typing import List, Dict
from domain.models import Position, AuditRecord
from app.ports import ReportExporter

class ExcelReportExporter(ReportExporter):
    """
    Excel implementation of ReportExporter using Pandas and XlsxWriter.
    Generates auditor-ready financial reports.
    """

    def export_report(self, positions: Dict[str, Position], audit_trail: List[AuditRecord], filename: str):
        # 1. Prepare Summary Data
        summary_data = []
        for p in positions.values():
            summary_data.append({
                "Asset": p.asset_id,
                "Current Balance": float(p.total_amount),
                "Avg Cost Basis ($)": float(p.cost_basis),
                "Realized PnL ($)": float(p.realized_pnl)
            })
        
        df_summary = pd.DataFrame(summary_data)

        # 2. Prepare Audit Trail Data
        audit_data = []
        for r in audit_trail:
            audit_data.append({
                "Timestamp": r.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "Asset": r.asset_id,
                "Buy Tx ID": r.buy_tx_id,
                "Sell Tx ID": r.sell_tx_id,
                "Amount": float(r.amount),
                "Buy Price": float(r.buy_price),
                "Sell Price": float(r.sell_price),
                "PnL Segment": float(r.realized_pnl)
            })
        
        df_audit = pd.DataFrame(audit_data)

        # 3. Write to Excel
        with pd.ExcelWriter(filename, engine='xlsxwriter') as writer:
            # Sheet 1: Summary
            df_summary.to_excel(writer, sheet_name='PnL Summary', index=False)
            
            # Sheet 2: Audit Trail
            df_audit.to_excel(writer, sheet_name='Audit Trail', index=False)
            
            # Formatting
            workbook = writer.book
            header_format = workbook.add_format({'bold': True, 'bg_color': '#D7E4BC', 'border': 1})
            decimal_format = workbook.add_format({'num_format': '0.00000000'})

            for sheet_name in ['PnL Summary', 'Audit Trail']:
                worksheet = writer.sheets[sheet_name]
                df = df_summary if sheet_name == 'PnL Summary' else df_audit
                
                # Format headers and columns
                for col_num, value in enumerate(df.columns.values):
                    worksheet.write(0, col_num, value, header_format)
                    
                    # Auto-adjust column width
                    column_len = max(df[value].astype(str).map(len).max(), len(value)) + 2
                    
                    # Apply 8-decimal format to numeric columns
                    if df[value].dtype in ['float64', 'int64']:
                        worksheet.set_column(col_num, col_num, column_len, decimal_format)
                    else:
                        worksheet.set_column(col_num, col_num, column_len)

        print(f"Report successfully exported to {filename}")
