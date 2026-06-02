import os
import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Optional

from dotenv import load_dotenv


load_dotenv()


class DatabaseManager:
    def __init__(self):
        self.db_path = Path(os.getenv("SQLITE_DB_PATH", "vector_db/meridian_wealth.db"))

    def database_exists(self) -> bool:
        return self.db_path.exists()

    def get_connection(self):
        if not self.database_exists():
            raise FileNotFoundError(
                f"SQLite database not found at {self.db_path}. "
                "Please keep meridian_wealth.db inside vector_db folder."
            )
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def get_schema_summary(self) -> Dict[str, Any]:
        if not self.database_exists():
            return {"error": f"Database not found at {self.db_path}"}

        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row["name"] for row in cur.fetchall()]
        schema = {}

        for table in tables:
            cur.execute(f"PRAGMA table_info({table})")
            schema[table] = [dict(row) for row in cur.fetchall()]

        conn.close()
        return schema

    def get_client(self, client_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM clients WHERE client_id = ?", (client_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    def get_holdings(self, client_id: str) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                h.client_id,
                h.ticker,
                h.company_name,
                h.shares,
                h.avg_cost_basis,
                h.current_price,
                h.sector,
                h.purchase_date,
                ROUND(h.shares * h.current_price, 2) AS current_value,
                ROUND((h.current_price - h.avg_cost_basis) * h.shares, 2) AS unrealized_gain_loss
            FROM holdings h
            WHERE h.client_id = ?
            ORDER BY current_value DESC
            """,
            (client_id,)
        )
        rows = [dict(row) for row in cur.fetchall()]
        conn.close()
        return rows

    def get_market_data_for_tickers(self, tickers: List[str]) -> List[Dict[str, Any]]:
        if not tickers:
            return []
        conn = self.get_connection()
        cur = conn.cursor()
        placeholders = ",".join(["?"] * len(tickers))
        cur.execute(f"SELECT * FROM market_data WHERE ticker IN ({placeholders})", tickers)
        rows = [dict(row) for row in cur.fetchall()]
        conn.close()
        return rows

    def get_client_context(self, client_id: Optional[str]) -> Dict[str, Any]:
        if not client_id:
            return {}

        if not self.database_exists():
            return {"error": f"Database not found at {self.db_path}"}

        client = self.get_client(client_id)
        if not client:
            return {"error": f"No client found for client_id={client_id}"}

        holdings = self.get_holdings(client_id)
        tickers = [h["ticker"] for h in holdings]
        market_data = self.get_market_data_for_tickers(tickers)

        total_value = round(sum(h["current_value"] for h in holdings), 2)
        total_gain_loss = round(sum(h["unrealized_gain_loss"] for h in holdings), 2)

        return {
            "client": client,
            "holdings": holdings,
            "market_data": market_data,
            "portfolio_summary": {
                "total_current_value": total_value,
                "total_unrealized_gain_loss": total_gain_loss,
                "number_of_holdings": len(holdings)
            }
        }


db_manager = DatabaseManager()
