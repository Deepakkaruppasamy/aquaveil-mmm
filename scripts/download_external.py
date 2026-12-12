"""Download the public macro data into data/raw/external/ (run on your own computer).

    python scripts/download_external.py

Files:
  fred_<series>.csv              six monthly US series from FRED, September 2020 - May 2024
  covid-stringency-index.csv     daily OxCGRT stringency index for the US from Our World in Data

Then rebuild:  make dataset && make check-data
"""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "external"
START, END = "2020-09-01", "2024-05-31"
FRED = ["CPIAUCSL", "UNRATE", "UMCSENT", "RSAFS", "IR3TIB01USM156N", "GASREGW"]
OWID = ("https://ourworldindata.org/grapher/covid.csv?v=1&csvType=filtered&useColumnShortNames=false"
        "&metric=stringency&interval=daily&relative=absolute&country=~USA")


def get(url: str, path: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "aquaveil-mmm data download"})
    with urllib.request.urlopen(req, timeout=120) as r:
        path.write_bytes(r.read())
    print(f"saved {path.relative_to(OUT.parents[2])} ({path.stat().st_size:,} bytes)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in FRED:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={START}&coed={END}"
        if sid == "GASREGW":                      # weekly -> monthly average
            url += "&fq=Monthly&fam=avg"
        get(url, OUT / f"fred_{sid}.csv")
    get(OWID, OUT / "covid-stringency-index.csv")


if __name__ == "__main__":
    main()
