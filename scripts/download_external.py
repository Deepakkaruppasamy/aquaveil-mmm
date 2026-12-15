"""Download the public US data into data/raw/external/ (run on your own computer).

    python scripts/download_external.py

Files:
  fred_<series>.csv            monthly US series from FRED (petrol price averaged to months)
  covid-stringency-index.csv   daily OxCGRT stringency index for the US, Our World in Data

Then rebuild:  make dataset
"""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "external"
US = {"CPIAUCSL": "2020-09-01", "UNRATE": "2020-09-01", "UMCSENT": "2020-09-01", "RSAFS": "2020-09-01",
      "IR3TIB01USM156N": "2020-09-01", "GASREGW": "2020-09-01"}
END = "2024-05-31"
OWID = ("https://ourworldindata.org/grapher/covid.csv?v=1&csvType=filtered&useColumnShortNames=false"
        "&metric=stringency&interval=daily&relative=absolute&country=~USA")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "aquaveil-mmm data download"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def save(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    print(f"saved {path.name} ({len(data):,} bytes)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid, start in US.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}&coed={END}"
        if sid == "GASREGW":                      # weekly -> monthly average
            url += "&fq=Monthly&fam=avg"
        save(OUT / f"fred_{sid}.csv", fetch(url))
    save(OUT / "covid-stringency-index.csv", fetch(OWID))


if __name__ == "__main__":
    main()
