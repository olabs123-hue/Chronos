"""Standalone local-only Chronos read-only research console.

Never bind to 0.0.0.0 for public use. No user authentication is implemented.
"""
from __future__ import annotations
import os
from datetime import datetime,timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from .store import ChronosStore
from .query import QueryEngine
from .quality import audit, QualityReport
from .model import utc_time

STATIC_INDEX=Path(__file__).resolve().parent/"static"/"index.html"
app=FastAPI(title="Chronos point-in-time data",version="0.3.0",
    description="Read-only localhost research console; synthetic demo is available via explicit seed command")

def db_path()->str:
    return os.environ.get("CHRONOS_DB","chronos.sqlite3")

def iso(value:datetime)->str:
    return utc_time(value).isoformat()

class QueryResponse(BaseModel):
    expression:str
    values:dict[str,str|None]
    plan:str

@app.get("/",include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_INDEX,media_type="text/html",
        headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
                 "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"})

@app.get("/health")
def health() -> dict[str, str]:
    return {"status":"ok","service":"chronos"}

@app.get("/query",response_model=QueryResponse)
def query(expression:str=Query(min_length=1,max_length=512)) -> QueryResponse:
    try:
        with ChronosStore(db_path()) as store:
            engine=QueryEngine(store)
            values=engine.execute(expression)
            return QueryResponse(expression=expression,
                values={key:str(value) if value is not None else None for key,value in values.items()},
                plan=engine.explain(expression))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.get("/quality")
def quality(instrument:str=Query(min_length=1,max_length=80),
            field:str=Query(min_length=1,max_length=80),as_of:datetime=Query(...)) -> QualityReport:
    try:
        as_of=utc_time(as_of)
        with ChronosStore(db_path()) as store:
            return audit(store,instrument,field,as_of=as_of)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.get("/history")
def history(instrument:str=Query(min_length=1,max_length=80),
            field:str=Query(min_length=1,max_length=80),as_of:datetime=Query(...),
            limit:int=Query(200,ge=1,le=500)) -> dict[str, object]:
    try:
        cutoff=utc_time(as_of)
        with ChronosStore(db_path()) as store:
            rows=[row for row in store.history(instrument,field)
                  if row.observation.known_at<=cutoff and row.observation.valid_at<=cutoff]
        rows.sort(key=lambda r:(r.observation.valid_at,r.observation.known_at,r.id),reverse=True)
        return {"instrument":instrument,"field":field,"as_of":iso(cutoff),
                "rows":[{"id":r.id,"valid_at":iso(r.observation.valid_at),
                    "known_at":iso(r.observation.known_at),"value":str(r.observation.value),
                    "source":r.observation.source} for r in rows[:limit]]}
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.get("/actions")
def actions(instrument:str=Query(min_length=1,max_length=80),as_of:datetime=Query(...),
            through:datetime=Query(...)) -> dict[str, object]:
    try:
        as_of=utc_time(as_of)
        through=utc_time(through)
        with ChronosStore(db_path()) as store:
            rows=store.actions_as_of(instrument,as_of=as_of,through=through)[:500]
        return {"instrument":instrument,"rows":[
            {"kind":a.kind,"effective_at":iso(a.effective_at),"known_at":iso(a.known_at),
             "numerator":str(a.numerator),"denominator":str(a.denominator),
             "cash":str(a.cash),"new_symbol":a.new_symbol} for a in rows]}
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.get("/overview")
def overview() -> dict[str, object]:
    with ChronosStore(db_path()) as store:
        db=store._db
        count=int(db.execute("SELECT COUNT(*) FROM observations").fetchone()[0])
        symbols=int(db.execute("SELECT COUNT(DISTINCT instrument) FROM observations").fetchone()[0])
        fields=int(db.execute("SELECT COUNT(DISTINCT instrument || char(0) || field) FROM observations").fetchone()[0])
        actions=int(db.execute("SELECT COUNT(*) FROM corporate_actions").fetchone()[0])
        # A small, explicit fictional AAPL EPS timeline used by the bundled demo.
        values=db.execute("""SELECT known_at,value FROM observations
            WHERE instrument='AAPL' AND field='eps'
            ORDER BY known_at,id LIMIT 24""").fetchall()
    return {"observations":count,"instruments":symbols,"datasets":fields,"actions":actions,
            "revision_timeline":[{"known_at":r["known_at"],"value":r["value"]} for r in values]}
