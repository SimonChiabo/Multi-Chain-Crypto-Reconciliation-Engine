# Multi-Chain Crypto Reconciliation Engine

## The Problem: Precision & Audit Risk
In the cryptocurrency ecosystem, the lack of a standardized and deterministic reconciliation process creates significant financial and regulatory risk. Standard financial tools often rely on floating-point arithmetic, which introduces rounding errors that accumulate across thousands of micro-transactions. For institutional-grade reporting (SOX, IFRS, GAAP), a "close enough" approach is unacceptable. Without a granular **Audit Trail** linking every disposition (sale) to its specific acquisition (buy), financial reports lack the defensibility required for high-stakes audits.

## The Solution: High-Precision Hexagonal Engine
The **Multi-Chain Crypto Reconciliation Engine** is a robust, deterministic system designed to eliminate financial inaccuracy. By utilizing a **Hexagonal Architecture (Ports and Adapters)**, the system decouples its core accounting logic from the volatile nature of external exchange APIs and database providers. 

This engine treats financial history as an immutable source of truth, processing transactions through a strict domain layer where data integrity is prioritized above all else.

## Key Features
- **Arithmetic Integrity**: Complete elimination of `float` types. The engine forces a global `decimal.Decimal` context with **28-digit precision**, ensuring accuracy down to the smallest satoshi across massive transaction volumes.
- **Deterministic FIFO Strategy**: Implements a First-In, First-Out cost-basis strategy using a lot-accounting model. Every purchase is tracked as a unique inventory "lot" until fully consumed.
- **Audit Defensibility**: Generates a comprehensive "Audit Trail" (Matching Pairs). Each disposition is explicitly linked to the acquisition(s) that covered it, reflecting the exact realized PnL for each segment.
- **Exchange Agnostic**: Integrated with `CCXT` (Async) but abstracted via ports, allowing the engine to ingest data from over 100+ exchanges (Binance, Bybit, Coinbase, etc.) without modifying core logic.

## Architecture Overview
The project is structured according to **Clean Architecture** principles to ensure maintainability and testability:

```text
├── domain/            # Core business logic (Inmutable & Pure)
│   ├── models.py      # Pydantic entities (Asset, Transaction, Position, AuditRecord)
│   └── engine.py      # Calculation motor & Cost-Basis strategies
├── app/               # Application logic (Use Cases)
│   ├── ports.py       # Interfaces defining Infrastructure requirements
│   └── service.py     # Orchestration of ingestion, reconciliation, and reporting
├── infrastructure/    # External communication (Adapters)
│   ├── ccxt_adapter.py# Async exchange integration
│   └── exporters.py   # Excel/CSV audit-ready report generation
└── main.py            # System bootstrap & CLI Interface
```

### Why Hexagonal?
By defining interfaces (`Ports`) in the application layer, the engine ensures that the **Domain** never knows about `ccxt`, `pandas`, or any specific database. This inversion of dependencies allows for:
1. **Mocked Testing**: Validating complex FIFO scenarios without real API connections.
2. **Provider Swapping**: Switching from Excel to a SQL database or a PDF generator requires zero changes to the accounting logic.

## Installation & Usage

### 1. Requirements
Ensure you have Python 3.11+ installed.
```bash
pip install -r requirements.txt
```

### 2. Running Reconciliation
The CLI provides a professional summary and generates the audit report.
```bash
# Setup environment variables (Optional: defaults to Demo Mode)
$env:PYTHONPATH="."
python main.py
```

### 3. Verification
Run the high-precision test suite to validate the FIFO logic and balance integrity:
```bash
pytest tests/
```

## Deliverables: The Excel Audit Report
The system produces a "Proof of Truth" Excel file designed for Financial Architects and Auditors:
- **PnL Summary**: A high-level overview of current holdings, cost basis, and cumulative realized gains per asset.
- **Audit Trail (Matching Pairs)**: A detailed ledger where every Sell transaction is broken down into segments, each tied to a specific Buy Transaction ID. 

This level of granularity transforms raw exchange data into a **transparent, audit-ready financial statement** that satisfies institutional compliance requirements.
