"""Fetch public SEC companyfacts, import with conservative filed-day proxy."""
import argparse,json
from pathlib import Path
from chronos.sec import download_companyfacts,ingest_file
from chronos import ChronosStore

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cik",type=int,required=True)
    p.add_argument("--user-agent",required=True)
    p.add_argument("--tag",default="EarningsPerShareBasic")
    p.add_argument("--unit",default="USD/shares")
    p.add_argument("--symbol",default="AAPL")
    p.add_argument("--db",default="chronos.sqlite3")
    args=p.parse_args()
    data=download_companyfacts(args.cik,user_agent=args.user_agent)
    Path("companyfacts.json").write_text(json.dumps(data,default=str),encoding="utf-8")
    with ChronosStore(args.db) as db:
        count=ingest_file("companyfacts.json",db,taxonomy="us-gaap",tag=args.tag,
                          unit=args.unit,instrument=args.symbol)
    print(f"Imported {count} observations (filed-day proxy only)")
if __name__=="__main__":main()
