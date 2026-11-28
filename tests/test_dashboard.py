"""Standalone console integration tests using a disposable fictional SQLite dataset."""
from datetime import datetime,timezone
import pytest
from fastapi.testclient import TestClient
from chronos.api import app
from chronos.demo_seed import seed

@pytest.fixture
def client(tmp_path,monkeypatch):
    db=tmp_path/"demo.sqlite3"
    assert seed(db)=={"observations":16,"actions":3}
    monkeypatch.setenv("CHRONOS_DB",str(db))
    return TestClient(app)

def test_dashboard_is_standalone_html(client):
    response=client.get("/")
    assert response.status_code==200
    assert "text/html" in response.headers["content-type"]
    assert "Chronos" in response.text
    assert "Revision Explorer" in response.text
    assert "Query Lab" in response.text
    assert "no-store" in response.headers["cache-control"]
    assert "default-src 'none'" in response.headers["content-security-policy"]

def test_overview_counts(client):
    r=client.get("/overview")
    assert r.status_code==200
    assert r.json()["observations"]==16
    assert r.json()["instruments"]==2
    assert r.json()["datasets"]==4
    assert r.json()["actions"]==3

def test_revision_visibility_changes_by_cutoff(client):
    url="/history"
    old=client.get(url,params={"instrument":"AAPL","field":"eps","as_of":"2024-03-03T23:59:59Z"})
    new=client.get(url,params={"instrument":"AAPL","field":"eps","as_of":"2024-05-01T23:59:59Z"})
    assert old.status_code==new.status_code==200
    assert [x["value"] for x in old.json()["rows"]]==["2.00"]
    assert [x["value"] for x in new.json()["rows"]]==["1.95","2.00"]
    assert all(x["known_at"]<="2024-03-03T23:59:59+00:00" for x in old.json()["rows"])

def test_query_returns_revision_at_selected_knowledge_time(client):
    expr='eps(AAPL, MSFT).as_of("2024-03-03")'
    early=client.get("/query",params={"expression":expr})
    late=client.get("/query",params={"expression":'eps(AAPL, MSFT).as_of("2024-05-01")'})
    assert early.json()["values"]=={"AAPL":"2.00","MSFT":"3.10"}
    assert late.json()["values"]=={"AAPL":"1.95","MSFT":"3.15"}

def test_actions_do_not_anticipate_future_events(client):
    query={"instrument":"AAPL","as_of":"2024-05-01T23:59:59Z","through":"2024-08-01T23:59:59Z"}
    assert client.get("/actions",params=query).json()["rows"]==[]
    query["as_of"]="2024-08-01T23:59:59Z"
    assert [x["kind"] for x in client.get("/actions",params=query).json()["rows"]]==["split","cash_dividend"]

def test_quality_and_input_rejection(client):
    q={"instrument":"AAPL","field":"eps","as_of":"2024-08-01T23:59:59Z"}
    r=client.get("/quality",params=q)
    assert r.status_code==200
    assert r.json()["revision_count"]==1
    assert client.get("/history",params={**q,"as_of":"2024-08-01"}).status_code==422
    assert client.get("/query",params={"expression":"__import__('os')"}).status_code==422
    assert client.post("/query",json={"expression":"hi"}).status_code==405

def test_seed_refuses_existing_data(tmp_path):
    path=tmp_path/"seed.sqlite3"
    seed(path)
    with pytest.raises(FileExistsError):
        seed(path)
