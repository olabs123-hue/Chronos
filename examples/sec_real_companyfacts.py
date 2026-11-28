"""Reproducible real SEC EDGAR research demo (operator-run, never bundled data).

Requires an identifiable SEC User-Agent in the environment:
    CHRONOS_SEC_USER_AGENT="Researcher Name contact@yourdomain.com"
    python examples/sec_real_companyfacts.py --cik 320193 --symbol AAPL

Actual retrieved values and accession numbers come from the SEC, not examples.
The "filed" field is a conservative day-level proxy for public availability.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from chronos import ChronosStore, QueryEngine
from chronos.sec import download_companyfacts, observations_from_companyfacts

SEC_URL="https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"

def annual_entries(companyfacts:dict,*,tag:str="EarningsPerShareBasic",
                   unit:str="USD/shares")->list[dict]:
    """Select annual-duration facts; keep amendments and later recitations.

    Start/end dates identify the duration so annual and quarterly EPS cannot mix.
    SEC data contains repeated comparative values; provenance is essential.
    """
    facts=companyfacts["facts"]["us-gaap"][tag]["units"][unit]
    selected=[]
    for item in facts:
        if item.get("form") not in ("10-K","10-K/A") or not all(
            key in item for key in ("start","end","filed","val","accn")
        ):continue
        try:
            days=(date.fromisoformat(item["end"])-date.fromisoformat(item["start"])).days
            value=Decimal(str(item["val"]))
        except (ValueError,TypeError,ArithmeticError):
            continue
        if 330<=days<=380 and value.is_finite():
            selected.append(item)
    return sorted(selected,key=lambda x:(x["end"],x["filed"],x["accn"]))

def run(cik:int,symbol:str,*,user_agent:str,output:Path,tag:str,
        source_json:Path|None=None)->dict:
    """Process a live SEC fetch or a previously downloaded raw SEC response."""
    if source_json is None:
        if not user_agent or "@" not in user_agent:
            raise ValueError("Set CHRONOS_SEC_USER_AGENT to a genuine contact identity")
        doc=download_companyfacts(cik,user_agent=user_agent)
    else:
        doc=json.loads(source_json.read_text(encoding="utf-8"),parse_float=Decimal)
    if int(doc.get("cik",-1))!=cik:
        raise ValueError("Requested CIK does not match SEC document")
    canonical=json.dumps(doc,sort_keys=True,default=str,separators=(",",":")).encode("utf-8")
    sha256=hashlib.sha256(canonical).hexdigest()
    entries=annual_entries(doc,tag=tag)
    if not entries:raise RuntimeError("No annual facts matching the requested tag and unit")
    # Select only annual-duration reports; the shared importer also records data
    # from multiple contexts if passed the whole companyfacts response.
    subset={"facts":{"us-gaap":{tag:{"units":{"USD/shares":entries}}}}}
    observations=observations_from_companyfacts(
        subset,taxonomy="us-gaap",tag=tag,unit="USD/shares",instrument=symbol)
    by_period={}
    for item in entries:by_period.setdefault((item["start"],item["end"]),[]).append(item)
    history=[{"period_start":start,"period_end":end,
              "versions":[{"filed":v["filed"],"accession":v["accn"],
                           "form":v["form"],"value":str(v["val"])}
                          for v in versions]}
             for (start,end),versions in sorted(by_period.items())
             if len(versions)>=2]
    revisions=[period for period in history if len(set(
        row["value"] for row in period["versions"]))>1]
    with ChronosStore() as store:
        store.append_many(observations)
        engine=QueryEngine(store)
        queries=[]
        for period in revisions[-5:]:
            versions=period["versions"]
            early=versions[0]["filed"]
            late=versions[-1]["filed"]
            # An as-of query returns the latest valid period up to the cutoff.
            # This is not necessarily the specific period under investigation.
            queries.append({"period_end":period["period_end"],
                "earliest_filed":early,"latest_filed":late,
                "earliest_value":versions[0]["value"],"latest_value":versions[-1]["value"],
                "accessions":[v["accession"] for v in versions]})
    payload={
        "source_url":SEC_URL.format(cik=cik),
        "source_sha256_canonical_json":sha256,
        "loaded_from":str(source_json) if source_json is not None else "live SEC API",
        "retrieved_at_utc":datetime.now(timezone.utc).isoformat(),
        "cik":cik,"entity_name":doc.get("entityName"),
        "symbol":symbol,"tag":tag,"unit":"USD/shares",
        "observation_count":len(observations),
        "annual_periods_with_multiple_filing_versions":len(history),
        "annual_periods_with_different_reported_values":len(revisions),
        "example_revisions":queries,
        "knowledge_timestamp_note":"filed day end-of-day UTC proxy, NOT intraday publication timestamp",
        "source_provenance":"values and accession numbers extracted from SEC companyfacts",
    }
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return payload

def main()->None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--cik",type=int,default=320193)
    parser.add_argument("--symbol",default="AAPL")
    parser.add_argument("--tag",default="EarningsPerShareBasic")
    parser.add_argument("--output",type=Path,default=Path("evidence/sec-companyfacts-report.json"))
    parser.add_argument("--source-json",type=Path,default=None,
                        help="Offline processing of a raw SEC companyfacts response")
    args=parser.parse_args()
    result=run(args.cik,args.symbol,
               user_agent=os.environ.get("CHRONOS_SEC_USER_AGENT",""),
               output=args.output,tag=args.tag,source_json=args.source_json)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
