"""SEC EDGAR companyfacts import; filed day is only a knowledge-time proxy."""
from __future__ import annotations
from datetime import date,datetime,time,timezone
from decimal import Decimal
from pathlib import Path
import json
from typing import Any, cast
from urllib.request import Request,urlopen
from .model import Observation
from .store import ChronosStore

def observations_from_companyfacts(document:dict[str, Any],*,taxonomy:str,tag:str,unit:str,
                                   instrument:str,limit:int=10000)->list[Observation]:
    if not 1<=limit<=100000:raise ValueError("invalid limit")
    entries=document["facts"][taxonomy][tag]["units"][unit]
    result=[]
    for item in entries:
        if not all(k in item for k in ("end","filed","val")):continue
        try:
            valid=datetime.combine(date.fromisoformat(item["end"]),time.max,tzinfo=timezone.utc)
            known=datetime.combine(date.fromisoformat(item["filed"]),time.max,tzinfo=timezone.utc)
            value=Decimal(str(item["val"]))
            if not value.is_finite():continue
            result.append(Observation(instrument,tag,valid,known,value,
                source=f"SEC EDGAR companyfacts: {item.get('accn','unknown')} ({unit}); filed-day proxy"))
        except (ValueError,TypeError,KeyError):continue
        if len(result)>=limit:break
    return result

def download_companyfacts(cik:int,*,user_agent:str,timeout:float=15)->dict[str, Any]:
    if not 1<=cik<=9999999999:raise ValueError("invalid CIK")
    if not user_agent.strip() or "@" not in user_agent:
        raise ValueError("SEC requests need identifying User-Agent containing email")
    url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    request=Request(url,headers={"User-Agent":user_agent,"Accept":"application/json"})
    with urlopen(request,timeout=timeout) as response:
        result = json.load(response,parse_float=Decimal)
        if not isinstance(result, dict):
            raise ValueError('SEC companyfacts response must be a JSON object')
        return cast(dict[str, Any], result)

def ingest_file(path:str|Path,store:ChronosStore,*,taxonomy:str,tag:str,unit:str,
                instrument:str)->int:
    document=json.loads(Path(path).read_text(encoding="utf-8"),parse_float=Decimal)
    observations=observations_from_companyfacts(document,taxonomy=taxonomy,tag=tag,
                                                unit=unit,instrument=instrument)
    store.append_many(observations)
    return len(observations)
