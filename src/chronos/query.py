"""Restricted query grammar and optimized/reference evaluators."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import re
from .store import ChronosStore,stamp
from .model import StoredObservation

GRAMMAR=re.compile(r'^\s*([A-Za-z][A-Za-z_0-9]*)\(([A-Z][A-Z0-9._-]*(?:\s*,\s*[A-Z][A-Z0-9._-]*)*)\)(?:\.rolling_mean\(([1-9][0-9]{0,3})\))?\.as_of\("(\d{4}-\d{2}-\d{2})"\)\s*$')
@dataclass(frozen=True,slots=True)
class QueryPlan:
    field:str
    instruments:tuple[str,...]
    as_of:datetime
    window:int=1
    def explain(self)->str:
        return (f"Indexed SQL scan: symbols={self.instruments}, field={self.field}, "
                f"valid_at<={stamp(self.as_of)}, known_at<={stamp(self.as_of)}; "
                f"latest known revision per valid instant; rolling window={self.window}")
def parse(expression:str)->QueryPlan:
    m=GRAMMAR.fullmatch(expression)
    if not m:raise ValueError("invalid Chronos query syntax")
    field,symbols,window,date=m.groups()
    when=datetime.fromisoformat(date).replace(tzinfo=timezone.utc)+timedelta(days=1)-timedelta(microseconds=1)
    names=tuple(s.strip() for s in symbols.split(","))
    if len(names)>50 or len(names)!=len(set(names)):raise ValueError("too many or duplicate symbols")
    n=int(window) if window else 1
    if n>1000:raise ValueError("window too large")
    return QueryPlan(field,names,when,n)
def reference(store:ChronosStore,plan:QueryPlan)->dict[str,Decimal|None]:
    answer={}
    for symbol in plan.instruments:
        versions: dict[datetime, StoredObservation] = {}
        for row in store.history(symbol,plan.field):
            o=row.observation
            if o.known_at>plan.as_of or o.valid_at>plan.as_of:continue
            old=versions.get(o.valid_at)
            if old is None or (o.known_at,row.id)>(old.observation.known_at,old.id):
                versions[o.valid_at]=row
        valid=sorted(versions,reverse=True)[:plan.window]
        values=[versions[t].observation.value for t in valid]
        answer[symbol]=(sum(values,Decimal(0))/Decimal(len(values)) if plan.window>1 else values[0]) if values else None
    return answer
class QueryEngine:
    def __init__(self,store:ChronosStore,*,cache_size:int=128) -> None:
        if cache_size<0:raise ValueError("invalid cache size")
        self.store=store
        self.cache_size=cache_size
        self._cache: dict[tuple[int, QueryPlan], dict[str, Decimal | None]] = {}
        self._order: list[tuple[int, QueryPlan]] = []
    def execute(self,expression:str,*,optimized:bool=True)->dict[str,Decimal|None]:
        plan=parse(expression)
        if not optimized:return reference(self.store,plan)
        key=(self.store.generation,plan)
        if key in self._cache:return dict(self._cache[key])
        result={s:self.store.latest_window(s,plan.field,valid_at=plan.as_of,as_of=plan.as_of,
                                           window=plan.window) for s in plan.instruments}
        if self.cache_size:
            if len(self._order)>=self.cache_size:self._cache.pop(self._order.pop(0),None)
            self._cache[key]=dict(result)
            self._order.append(key)
        return result
    def explain(self,expression:str)->str:return parse(expression).explain()
