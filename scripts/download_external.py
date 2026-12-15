"""Download the public data for the India dataset into data/raw/external/ (run on your own computer).

    python scripts/download_external.py
    python scripts/india_reference_data.py     # Indian tables compiled from official releases

Files:
  fred_DEXINUS.csv, fred_DEXUSUK.csv    monthly exchange rates (rupees per US dollar, dollars per pound);
                                        their averages are the fixed conversion rates
  fred_INDCPIALLMINMEI.csv              India consumer price index (OECD, 2015 = 100)
  fred_INDIR3TIB01STM.csv               India 3-month interbank rate (OECD)
  covid-stringency-index.csv            daily OxCGRT stringency index for India, Our World in Data

Then rebuild:  make dataset
"""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "external"
FRED = {  # series: (start, monthly-average aggregation needed)
    "DEXINUS": ("2020-11-01", True), "DEXUSUK": ("2020-11-01", True),
    "INDCPIALLMINMEI": ("2020-09-01", False), "INDIR3TIB01STM": ("2020-09-01", False),
}
END = "2024-05-31"
OWID = ("https://ourworldindata.org/grapher/covid.csv?v=1&csvType=filtered&useColumnShortNames=false"
        "&metric=stringency&interval=daily&relative=absolute&country=~IND")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "aquaveil-mmm data download"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def save(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    print(f"saved {path.name} ({len(data):,} bytes)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid, (start, monthly) in FRED.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}&coed={END}"
        if monthly:                               # daily -> monthly average
            url += "&fq=Monthly&fam=avg"
        save(OUT / f"fred_{sid}.csv", fetch(url))
    save(OUT / "covid-stringency-index.csv", fetch(OWID))


if __name__ == "__main__":
    main()
