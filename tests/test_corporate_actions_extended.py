"""Corporate-action edge cases: bitemporal knowledge, splits, dividends and mergers."""
from datetime import datetime,timezone
from decimal import Decimal
from chronos.actions import CorporateAction,apply_entitlements,adjust_historical_close
from chronos import ChronosStore

def at(s):return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

def test_merger_is_invisible_before_knowledge_date():
    merger=CorporateAction("OLD","merger",at("2024-05-01"),at("2024-04-20"),
                           numerator=Decimal("3"),denominator=Decimal("2"),
                           cash=Decimal("1.25"),new_symbol="NEW")
    old=apply_entitlements("OLD",Decimal("10"),through=at("2024-06-01"),
                           known_as_of=at("2024-04-01"),actions=[merger])
    assert (old.symbol,old.shares,old.cash_received)==("OLD",Decimal("10"),Decimal("0"))
    new=apply_entitlements("OLD",Decimal("10"),through=at("2024-06-01"),
                           known_as_of=at("2024-06-01"),actions=[merger])
    assert (new.symbol,new.shares,new.cash_received)==("NEW",Decimal("15"),Decimal("12.50"))

def test_split_dividend_and_ticker_change_apply_in_event_order():
    actions=[
        CorporateAction("OLD","split",at("2024-03-01"),at("2024-02-15"),numerator=Decimal("4")),
        CorporateAction("OLD","cash_dividend",at("2024-04-01"),at("2024-03-01"),cash=Decimal("0.25")),
        CorporateAction("OLD","symbol_change",at("2024-05-01"),at("2024-04-10"),new_symbol="NEW"),
        CorporateAction("NEW","cash_dividend",at("2024-06-01"),at("2024-05-01"),cash=Decimal("0.10")),
    ]
    result=apply_entitlements("OLD",Decimal("10"),through=at("2024-07-01"),
                              known_as_of=at("2024-07-01"),actions=list(reversed(actions)))
    assert (result.symbol,result.shares,result.cash_received)==("NEW",Decimal("40"),Decimal("14.00"))

def test_no_historical_price_adjustment_across_merger():
    merger=CorporateAction("X","merger",at("2024-06-01"),at("2024-05-01"),
                           numerator=Decimal("2"),new_symbol="Y")
    assert adjust_historical_close(Decimal("100"),price_at=at("2024-01-01"),
                                   target_at=at("2024-07-01"),known_as_of=at("2024-07-01"),
                                   actions=[merger])==Decimal("100")

def test_merger_persists_as_immutable_action():
    a=CorporateAction("X","merger",at("2024-06-01"),at("2024-05-01"),new_symbol="Y",
                      numerator=Decimal("3"),denominator=Decimal("2"),cash=Decimal("2"))
    with ChronosStore() as db:
        db.append_action(a)
        assert db.actions_as_of("X",as_of=at("2024-04-01"),through=at("2024-07-01"))==[]
        assert db.actions_as_of("X",as_of=at("2024-07-01"),through=at("2024-07-01"))==[a]
