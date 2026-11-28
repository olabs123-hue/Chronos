from datetime import datetime, timezone
from decimal import Decimal
import sqlite3
import pytest
from fastapi.testclient import TestClient
from chronos import ChronosStore,Observation,CorporateAction,adjust_historical_close,QueryEngine
from chronos.api import app
from chronos.quality import audit
from chronos.sec import observations_from_companyfacts

def t(s):return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

def test_point_in_time_revisions():
    with ChronosStore() as db:
        db.append(Observation("AAPL","eps",t("2023-12-31"),t("2024-02-01"),"2.00"))
        db.append(Observation("AAPL","eps",t("2023-12-31"),t("2024-04-10"),"1.95"))
        old=db.point_in_time("AAPL","eps",valid_at=t("2023-12-31"),as_of=t("2024-03-03"))
        new=db.point_in_time("AAPL","eps",valid_at=t("2023-12-31"),as_of=t("2024-05-01"))
        assert old.observation.value==Decimal("2.00")
        assert new.observation.value==Decimal("1.95")
        assert db.count()==2

def test_immutability():
    with ChronosStore() as db:
        db.append(Observation("X","px",t("2024-01-01"),t("2024-01-02"),"2"))
        with pytest.raises(sqlite3.DatabaseError,match="immutable"):
            db._db.execute("DELETE FROM observations")

def test_window_and_reference():
    with ChronosStore() as db:
        db.append_many([Observation("X","px_last",t("2024-01-01"),t("2024-01-02"),"10"),
                        Observation("X","px_last",t("2024-01-02"),t("2024-01-03"),"20"),
                        Observation("X","px_last",t("2024-01-01"),t("2024-01-04"),"12")])
        q=QueryEngine(db)
        expression='px_last(X).rolling_mean(2).as_of("2024-03-03")'
        assert q.execute(expression)==q.execute(expression,optimized=False)=={"X":Decimal(16)}
        db.append(Observation("X","px_last",t("2024-01-02"),t("2024-01-05"),"30"))
        assert q.execute(expression)=={"X":Decimal(21)}

def test_actions():
    split=CorporateAction("X","split",t("2024-06-01"),t("2024-05-15"),Decimal(4))
    args=dict(value=Decimal(100),price_at=t("2024-01-01"),target_at=t("2024-08-01"))
    assert adjust_historical_close(**args,known_as_of=t("2024-05-01"),actions=[split])==100
    assert adjust_historical_close(**args,known_as_of=t("2024-08-01"),actions=[split])==25
    with ChronosStore() as db:
        db.append_action(split)
        assert len(db.actions_as_of("X",as_of=t("2024-08-01"),through=t("2024-08-01")))==1

def test_quality_and_sec():
    with ChronosStore() as db:
        db.append(Observation("X","px",t("2024-01-01"),t("2024-01-02"),"2"))
        assert audit(db,"X","px",as_of=t("2024-02-01")).samples==1
    data={"facts":{"us-gaap":{"EarningsPerShareBasic":{"units":{"USD/shares":[
        {"end":"2023-12-31","filed":"2024-02-01","val":2.5}]}}}}}
    got=observations_from_companyfacts(data,taxonomy="us-gaap",tag="EarningsPerShareBasic",
                                        unit="USD/shares",instrument="X")
    assert len(got)==1 and got[0].known_at.hour==23

def test_fastapi(monkeypatch,tmp_path):
    p=tmp_path/"db.sqlite3"
    with ChronosStore(p) as db:
        db.append(Observation("AAPL","px_last",t("2024-01-01"),t("2024-01-02"),"12"))
    monkeypatch.setenv("CHRONOS_DB",str(p))
    client=TestClient(app)
    response=client.get("/query",params={"expression":'px_last(AAPL).as_of("2024-03-03")'})
    assert response.status_code==200 and response.json()["values"]=={"AAPL":"12"}
    assert client.get("/query",params={"expression":"bad"}).status_code==422
