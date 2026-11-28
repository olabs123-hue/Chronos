"""Local read-only FastAPI service. Not safe for Internet exposure."""
from __future__ import annotations
import os
from datetime import datetime
from fastapi import FastAPI,HTTPException,Query
from pydantic import BaseModel
from .store import ChronosStore
from .query import QueryEngine
from .quality import audit

app=FastAPI(title="Chronos point-in-time data",version="0.2.0")
class QueryResponse(BaseModel):
    expression:str
    values:dict[str,str|None]
    plan:str

@app.get("/health")
def health():return {"status":"ok"}

@app.get("/query",response_model=QueryResponse)
def query(expression:str=Query(min_length=1,max_length=512)):
    try:
        with ChronosStore(os.environ.get("CHRONOS_DB","chronos.sqlite3")) as store:
            engine=QueryEngine(store)
            values=engine.execute(expression)
            return QueryResponse(expression=expression,
                values={key:str(value) if value is not None else None for key,value in values.items()},
                plan=engine.explain(expression))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.get("/quality")
def quality(instrument:str=Query(min_length=1,max_length=80),
            field:str=Query(min_length=1,max_length=80),as_of:datetime=Query(...)):
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise HTTPException(status_code=422,detail="as_of must include timezone")
    with ChronosStore(os.environ.get("CHRONOS_DB","chronos.sqlite3")) as store:
        return audit(store,instrument,field,as_of=as_of)
