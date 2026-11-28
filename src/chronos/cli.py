from datetime import datetime,timezone
from decimal import Decimal
from . import ChronosStore,Observation,QueryEngine
def main() -> None:
    def t(s: str) -> datetime:return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
    with ChronosStore() as store:
        store.append(Observation("AAPL","eps",t("2023-12-31"),t("2024-02-01"),Decimal("2.00")))
        store.append(Observation("AAPL","eps",t("2023-12-31"),t("2024-04-10"),Decimal("1.95")))
        engine=QueryEngine(store)
        for cutoff in ("2024-03-03","2024-05-01"):
            print(cutoff,engine.execute('eps(AAPL).as_of("'+cutoff+'")'))
if __name__=="__main__":main()
