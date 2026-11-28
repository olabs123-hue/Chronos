# SEC EDGAR knowledge-time provenance

Chronos uses the publicly documented SEC companyfacts endpoint:
https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json
Official documentation: https://www.sec.gov/search-filings/edgar-application-programming-interfaces

## What the importer actually knows

- Each companyfacts data point provides an XBRL period end, accession, form, filed day, and value.
- The importer records the period's end date as `valid_at` at 23:59:59.999999 UTC.
- The importer sets `known_at` to **end of the filed day (UTC)**, not filing acceptance
  or public dissemination time. This intentionally avoids asserting same-day intraday
  visibility that cannot be established from a filed date alone.
- A 10-K/A revision becomes a new immutable observation; it never rewrites the prior filing.
- XBRL units and tag should be selected explicitly. Mixed units must not be combined.
- No exchange time zone, after-hours trading calendar or SEC dissemination feed is implied.

## Reproducible offline evidence

`tests/fixtures/sec_companyfacts_synthetic.json` is EXPLICITLY SYNTHETIC.
`tests/test_sec_ingestion.py` proves amended revisions are not visible before their
filed-day proxy and rejects non-finite or invalid inputs. It is not proof of live SEC networking.

## Live test procedure (operator action)

1. Use your own real identifying SEC User-Agent, following SEC fair-access rules.
2. Run the opt-in example script against the public SEC endpoint.
3. Verify the accession IDs, company identity, taxonomy, unit, filed dates, and
   amendment chronology against source filing records.
4. Record the download date and source URL outside the repository if data is sensitive.
5. Compare historical queries with and without subsequent amendments.

No live SEC fetch was performed by GitHub CI. Do not describe the offline fixture as real data.
SEC official fair access guidance: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
