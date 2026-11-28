"""Seed a brand-new Chronos database with clearly fictional research examples.

Run:
    python -m chronos.demo_seed --db chronos-demo.sqlite3
    CHRONOS_DB=chronos-demo.sqlite3 uvicorn chronos.api:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
from .store import ChronosStore
from .model import Observation
from .actions import CorporateAction

def t(s:str)->datetime:
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

def seed(path:str|Path)->dict[str,int]:
    path=Path(path)
    if path.exists():
        raise FileExistsError(f"Refusing to modify an existing database: {path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    with ChronosStore(path) as db:
        rows=[
            # The financial values in this file are invented demo values.
            Observation("AAPL","eps",t("2023-12-31"),t("2024-02-01"),Decimal("2.00"),"FICTIONAL DEMO"),
            Observation("AAPL","eps",t("2023-12-31"),t("2024-04-10"),Decimal("1.95"),"FICTIONAL DEMO revision"),
            Observation("MSFT","eps",t("2023-12-31"),t("2024-02-03"),Decimal("3.10"),"FICTIONAL DEMO"),
            Observation("MSFT","eps",t("2023-12-31"),t("2024-04-15"),Decimal("3.15"),"FICTIONAL DEMO revision"),
        ]
        for month in range(1,7):
            for instrument,base in (("AAPL",Decimal("100")),("MSFT",Decimal("200"))):
                rows.append(Observation(instrument,"px_last",t(f"2024-{month:02d}-20"),
                    t(f"2024-{month:02d}-21"),base+Decimal(month*3),"FICTIONAL DEMO"))
        db.append_many(rows)
        actions=[
            CorporateAction("AAPL","split",t("2024-06-01"),t("2024-05-15"),Decimal(4)),
            CorporateAction("AAPL","cash_dividend",t("2024-07-01"),t("2024-06-15"),
                            cash=Decimal("0.20")),
            CorporateAction("MSFT","symbol_change",t("2024-08-01"),t("2024-07-05"),
                            new_symbol="MSFX"),
        ]
        for action in actions:db.append_action(action)
        return {"observations":db.count(),"actions":len(actions)}

def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",default="chronos-demo.sqlite3")
    args=parser.parse_args()
    print(seed(args.db))

if __name__=="__main__":main()
