"""Download the public data into data/raw/external/ (run on your own computer).

    python scripts/download_external.py

Files:
  fred_<series>.csv                           monthly US and UK series from FRED
  covid-stringency-index.csv                  daily OxCGRT stringency index (US and UK), Our World in Data
  govuk_bank_holidays_england_and_wales.csv   official UK bank holidays (gov.uk)
  govuk_weekly_road_fuel_prices.csv           weekly UK petrol prices: see the note printed at the end

Then rebuild:  make dataset && make dataset DATA_BRAND=f7e5ba
"""
import csv
import json
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "external"
US = {"CPIAUCSL": "2020-09-01", "UNRATE": "2020-09-01", "UMCSENT": "2020-09-01", "RSAFS": "2020-09-01",
      "IR3TIB01USM156N": "2020-09-01", "GASREGW": "2020-09-01"}
UK = {"GBRCPIALLMINMEI": "2021-04-01", "LRHUTTTTGBM156S": "2021-04-01", "CSCICP02GBM460S": "2021-04-01",
      "IR3TIB01GBM156N": "2021-04-01", "GBRSLRTTO01GPSAM": "2021-01-01"}
END = "2024-05-31"
OWID = ("https://ourworldindata.org/grapher/covid.csv?v=1&csvType=filtered&useColumnShortNames=false"
        "&metric=stringency&interval=daily&relative=absolute&country=USA~GBR")
BANK_HOLIDAYS = "https://www.gov.uk/bank-holidays.json"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "aquaveil-mmm data download"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def save(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    print(f"saved {path.name} ({len(data):,} bytes)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid, start in {**US, **UK}.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}&coed={END}"
        if sid == "GASREGW":                      # weekly -> monthly average
            url += "&fq=Monthly&fam=avg"
        save(OUT / f"fred_{sid}.csv", fetch(url))
    save(OUT / "covid-stringency-index.csv", fetch(OWID))

    events = json.loads(fetch(BANK_HOLIDAYS))["england-and-wales"]["events"]
    with open(OUT / "govuk_bank_holidays_england_and_wales.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "title"])
        w.writerows((e["date"], e["title"]) for e in events if "2021-01-01" <= e["date"] <= "2024-12-31")
    print("saved govuk_bank_holidays_england_and_wales.csv")

    print("\nUK petrol prices: download 'Weekly road fuel prices (CSV) 2018 to 2026' from\n"
          "https://www.gov.uk/government/statistics/weekly-road-fuel-prices and save the Date and\n"
          "ULSP pump price columns as govuk_weekly_road_fuel_prices.csv (Date, ULSP_pence_per_litre).")


if __name__ == "__main__":
    main()
