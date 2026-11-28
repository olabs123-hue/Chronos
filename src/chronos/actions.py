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
    def __post_init__(self) -> None:
        if not self.instrument.strip() or self.kind not in ("split","cash_dividend","symbol_change","merger"):
            raise ValueError("invalid action")
        object.__setattr__(self,"effective_at",utc_time(self.effective_at))
        object.__setattr__(self,"known_at",utc_time(self.known_at))
        for name in ("numerator","denominator","cash"):
            object.__setattr__(self,name,exact_value(getattr(self,name)))
        if self.kind in ("split","merger") and (self.numerator<=0 or self.denominator<=0):
            raise ValueError("split ratio must be positive")
        if self.kind=="cash_dividend" and self.cash<0:raise ValueError("negative dividend")
        if self.kind in ("symbol_change","merger") and not self.new_symbol.strip():raise ValueError("missing new symbol")
        if self.kind=="merger" and self.cash<0:raise ValueError("negative merger cash")
def adjust_historical_close(value:Decimal,*,price_at:datetime,target_at:datetime,
                            known_as_of:datetime,actions:list[CorporateAction])->Decimal:
    start,target,known=map(utc_time,(price_at,target_at,known_as_of))
    if target<start:raise ValueError("target before price")
    result=exact_value(value)
    eligible=sorted((a for a in actions if start<a.effective_at<=target and a.known_at<=known
                     and a.kind in ("split","cash_dividend")),key=lambda a:(a.effective_at,a.known_at))
    for action in eligible:
        if action.kind=="split":result*=action.denominator/action.numerator
        elif action.kind=="cash_dividend":result-=action.cash
    return result


@dataclass(frozen=True,slots=True)
class Entitlement:
    """Fictional holdings change; fractional shares and tax are NOT rounded."""
    symbol:str
    shares:Decimal
    cash_received:Decimal

def apply_entitlements(symbol:str,shares:Decimal,*,known_as_of:datetime,
                       through:datetime,actions:list[CorporateAction])->Entitlement:
    """Simulate cumulative event entitlements without assuming future knowledge.

    A merger converts old shares to (numerator/denominator) new shares plus
    cash-per-old-share. A cash dividend contributes cash-per-current-share.
    This is a simplified single-security model, not settlement/legal advice.
    """
    shares=exact_value(shares)
    if shares<0:raise ValueError("holdings cannot be negative")
    cash=Decimal(0)
    cutoff,through=map(utc_time,(known_as_of,through))
    current=symbol
    for action in sorted(actions,key=lambda a:(a.effective_at,a.known_at)):
        if action.known_at>cutoff or action.effective_at>through:
            continue
        if action.instrument!=current:
            continue
        if action.kind=="split":
            shares*=action.numerator/action.denominator
        elif action.kind=="cash_dividend":
            cash+=shares*action.cash
        elif action.kind=="symbol_change":
            current=action.new_symbol
        elif action.kind=="merger":
            cash+=shares*action.cash
            shares*=action.numerator/action.denominator
            current=action.new_symbol
    return Entitlement(current,shares,cash)
