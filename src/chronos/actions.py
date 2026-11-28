"""Small bitemporal corporate-action model; not a total-return calculation."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from .model import utc_time, exact_value
@dataclass(frozen=True,slots=True)
class CorporateAction:
    instrument:str
    kind:str
    effective_at:datetime
    known_at:datetime
    numerator:Decimal=Decimal("1")
    denominator:Decimal=Decimal("1")
    cash:Decimal=Decimal("0")
    new_symbol:str=""
    def __post_init__(self):
        if not self.instrument.strip() or self.kind not in ("split","cash_dividend","symbol_change"):
            raise ValueError("invalid action")
        object.__setattr__(self,"effective_at",utc_time(self.effective_at))
        object.__setattr__(self,"known_at",utc_time(self.known_at))
        for name in ("numerator","denominator","cash"):
            object.__setattr__(self,name,exact_value(getattr(self,name)))
        if self.kind=="split" and (self.numerator<=0 or self.denominator<=0):
            raise ValueError("split ratio must be positive")
        if self.kind=="cash_dividend" and self.cash<0:raise ValueError("negative dividend")
        if self.kind=="symbol_change" and not self.new_symbol.strip():raise ValueError("missing new symbol")
def adjust_historical_close(value:Decimal,*,price_at:datetime,target_at:datetime,
                            known_as_of:datetime,actions:list[CorporateAction])->Decimal:
    start,target,known=map(utc_time,(price_at,target_at,known_as_of))
    if target<start:raise ValueError("target before price")
    result=exact_value(value)
    eligible=sorted((a for a in actions if start<a.effective_at<=target and a.known_at<=known
                     and a.kind!="symbol_change"),key=lambda a:(a.effective_at,a.known_at))
    for action in eligible:
        if action.kind=="split":result*=action.denominator/action.numerator
        elif action.kind=="cash_dividend":result-=action.cash
    return result
