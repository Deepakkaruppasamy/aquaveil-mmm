"""Write the Indian reference tables into data/raw/external/ (no download needed).

These values were compiled by hand from official Indian releases, with the source on every row:
  india_gazetted_holidays.csv           DoPT lists of gazetted holidays for central government offices
                                        in Delhi (2020-2024 lists; 2024 also in the Gazette of India)
  plfs_urban_unemployment_quarterly.csv PLFS quarterly bulletins (MoSPI): urban unemployment rate,
                                        current weekly status, age 15+
  rbi_consumer_confidence_csi.csv       RBI Consumer Confidence Survey: current situation index (CSI)
                                        for each two-monthly round; the July 2023 value is not in the
                                        release text (RBI: "a shade lower" than May), so May is carried
  ppac_petrol_delhi_official.csv        PPAC retail selling prices of petrol at Delhi (official
                                        revisions from December 2021)
  ppac_petrol_delhi_fy_average.csv      PPAC yearly average petrol price at Delhi (Rajya Sabha answer)

Run: python scripts/india_reference_data.py
"""
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "external"

TABLES = {
    "india_gazetted_holidays.csv": """\
date,holiday,source
2020-11-30,Guru Nanak's Birthday,DoPT gazetted holidays 2020 (Delhi)
2020-12-25,Christmas Day,DoPT gazetted holidays 2020 (Delhi)
2021-01-26,Republic Day,DoPT OM 10.06.2020 (2021 list)
2021-03-29,Holi,DoPT OM 10.06.2020 (2021 list)
2021-04-02,Good Friday,DoPT OM 10.06.2020 (2021 list)
2021-04-21,Ram Navami,DoPT OM 10.06.2020 (2021 list)
2021-04-25,Mahavir Jayanti,DoPT OM 10.06.2020 (2021 list)
2021-05-14,Id-ul-Fitr,DoPT OM 10.06.2020 (2021 list)
2021-05-26,Buddha Purnima,DoPT OM 10.06.2020 (2021 list)
2021-07-21,Id-ul-Zuha (Bakrid),DoPT OM 10.06.2020 (2021 list)
2021-08-15,Independence Day,DoPT OM 10.06.2020 (2021 list)
2021-08-19,Muharram,DoPT OM 10.06.2020 (2021 list)
2021-08-30,Janmashtami,DoPT OM 10.06.2020 (2021 list)
2021-10-02,Mahatma Gandhi's Birthday,DoPT OM 10.06.2020 (2021 list)
2021-10-15,Dussehra,DoPT OM 10.06.2020 (2021 list)
2021-10-19,Milad-un-Nabi,DoPT OM 10.06.2020 (2021 list)
2021-11-04,Diwali,DoPT OM 10.06.2020 (2021 list)
2021-11-19,Guru Nanak's Birthday,DoPT OM 10.06.2020 (2021 list)
2021-12-25,Christmas Day,DoPT OM 10.06.2020 (2021 list)
2022-01-26,Republic Day,DoPT OM 08.06.2021 (2022 list)
2022-03-01,Maha Shivratri,DoPT OM 08.06.2021 (2022 list)
2022-03-18,Holi,DoPT OM 08.06.2021 (2022 list)
2022-04-14,Mahavir Jayanti,DoPT OM 08.06.2021 (2022 list)
2022-04-15,Good Friday,DoPT OM 08.06.2021 (2022 list)
2022-05-03,Id-ul-Fitr,DoPT OM 08.06.2021 (2022 list)
2022-05-16,Buddha Purnima,DoPT OM 08.06.2021 (2022 list)
2022-07-10,Id-ul-Zuha (Bakrid),DoPT OM 08.06.2021 (2022 list)
2022-08-09,Muharram,DoPT OM 08.06.2021 (2022 list)
2022-08-15,Independence Day,DoPT OM 08.06.2021 (2022 list)
2022-08-19,Janmashtami,DoPT OM 08.06.2021 (2022 list)
2022-10-02,Mahatma Gandhi's Birthday,DoPT OM 08.06.2021 (2022 list)
2022-10-05,Dussehra,DoPT OM 08.06.2021 (2022 list)
2022-10-09,Milad-un-Nabi,DoPT OM 08.06.2021 (2022 list)
2022-10-24,Diwali,DoPT OM 08.06.2021 (2022 list)
2022-11-08,Guru Nanak's Birthday,DoPT OM 08.06.2021 (2022 list)
2022-12-25,Christmas Day,DoPT OM 08.06.2021 (2022 list)
2023-01-26,Republic Day,DoPT OM 16.06.2022 (2023 list)
2023-03-08,Holi,DoPT OM 16.06.2022 (2023 list)
2023-03-30,Ram Navami,DoPT OM 16.06.2022 (2023 list)
2023-04-04,Mahavir Jayanti,DoPT OM 16.06.2022 (2023 list)
2023-04-07,Good Friday,DoPT OM 16.06.2022 (2023 list)
2023-04-22,Id-ul-Fitr,DoPT OM 16.06.2022 (2023 list)
2023-05-05,Buddha Purnima,DoPT OM 16.06.2022 (2023 list)
2023-06-29,Id-ul-Zuha (Bakrid),DoPT OM 16.06.2022 (2023 list)
2023-07-29,Muharram,DoPT OM 16.06.2022 (2023 list)
2023-08-15,Independence Day,DoPT OM 16.06.2022 (2023 list)
2023-09-07,Janmashtami,DoPT OM 16.06.2022 (2023 list)
2023-09-28,Milad-un-Nabi,DoPT OM 16.06.2022 (2023 list)
2023-10-02,Mahatma Gandhi's Birthday,DoPT OM 16.06.2022 (2023 list)
2023-10-24,Dussehra,DoPT OM 16.06.2022 (2023 list)
2023-11-12,Diwali,DoPT OM 16.06.2022 (2023 list)
2023-11-27,Guru Nanak's Birthday,DoPT OM 16.06.2022 (2023 list)
2023-12-25,Christmas Day,DoPT OM 16.06.2022 (2023 list)
2024-01-26,Republic Day,DoPT OM 03.07.2023 (2024 list)
2024-03-25,Holi,DoPT OM 03.07.2023 (2024 list)
2024-03-29,Good Friday,DoPT OM 03.07.2023 (2024 list)
2024-04-11,Id-ul-Fitr,DoPT OM 03.07.2023 (2024 list)
2024-04-17,Ram Navami,DoPT OM 03.07.2023 (2024 list)
2024-04-21,Mahavir Jayanti,DoPT OM 03.07.2023 (2024 list)
2024-05-23,Buddha Purnima,DoPT OM 03.07.2023 (2024 list)
""",
    "plfs_urban_unemployment_quarterly.csv": """\
quarter_start,unemployment_rate,source
2020-07-01,13.2,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2020-10-01,10.3,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2021-01-01,9.3,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2021-04-01,12.6,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2021-07-01,9.8,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2021-10-01,8.7,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2022-01-01,8.2,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2022-04-01,7.6,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2022-07-01,7.2,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2022-10-01,7.2,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2023-01-01,6.8,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2023-04-01,6.6,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2023-07-01,6.6,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2023-10-01,6.5,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2024-01-01,6.7,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
2024-04-01,6.6,PLFS Quarterly Bulletin (MoSPI) urban CWS age 15+
""",
    "rbi_consumer_confidence_csi.csv": """\
survey_month,current_situation_index,note
2020-09-01,49.9,RBI Consumer Confidence Survey
2020-11-01,52.3,RBI Consumer Confidence Survey
2021-01-01,55.5,RBI Consumer Confidence Survey
2021-03-01,53.1,RBI Consumer Confidence Survey
2021-05-01,48.5,RBI Consumer Confidence Survey
2021-07-01,48.6,RBI Consumer Confidence Survey
2021-09-01,57.7,RBI Consumer Confidence Survey
2021-11-01,62.3,RBI Consumer Confidence Survey
2022-01-01,63.7,RBI Consumer Confidence Survey
2022-03-01,71.7,RBI Consumer Confidence Survey
2022-05-01,75.9,RBI Consumer Confidence Survey
2022-07-01,77.3,RBI Consumer Confidence Survey
2022-09-01,80.6,RBI Consumer Confidence Survey
2022-11-01,83.5,RBI Consumer Confidence Survey
2023-01-01,84.8,RBI CCS: +1.3 points from Nov 2022
2023-03-01,87.0,RBI CCS: +2.2 points from Jan 2023
2023-05-01,88.5,RBI CCS: +1.5 points from Mar 2023
2023-07-01,88.5,RBI CCS: 'a shade lower' than May 2023; value not published in text; May carried forward
2023-09-01,92.2,RBI CCS: Nov 2023 'unchanged at 92.2 from the previous round'
2023-11-01,92.2,RBI Consumer Confidence Survey
2024-01-01,95.1,RBI Consumer Confidence Survey
2024-03-01,98.5,RBI Consumer Confidence Survey
2024-05-01,97.1,RBI Consumer Confidence Survey
""",
    "ppac_petrol_delhi_official.csv": """\
effective_date,petrol_rs_per_litre,source
2021-12-01,95.41,PPAC: Delhi price after VAT cut (held until 21 Mar 2022)
2022-04-01,101.81,PPAC table 'RSP of petrol at Delhi since April 2022'
2022-04-02,102.61,PPAC table 'RSP of petrol at Delhi since April 2022'
2022-04-03,103.41,PPAC table 'RSP of petrol at Delhi since April 2022'
2022-04-06,105.41,PPAC: last revision on 6 Apr 2022
2022-05-22,96.72,PPAC: after central excise cut of 21 May 2022
2024-03-15,94.72,PPAC: OMCs cut Rs 2 per litre in March 2024
""",
    "ppac_petrol_delhi_fy_average.csv": """\
financial_year,avg_petrol_rs_per_litre,source
2020-21,80.84,PPAC via Rajya Sabha Unstarred Q 776 (29.07.2024)
2021-22,98.05,PPAC via Rajya Sabha Unstarred Q 776 (29.07.2024)
2022-23,97.90,PPAC via Rajya Sabha Unstarred Q 776 (29.07.2024)
2023-24,96.63,PPAC via Rajya Sabha Unstarred Q 776 (29.07.2024)
""",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in TABLES.items():
        (OUT / name).write_text(text)
        print(f"saved {name} ({text.count(chr(10)) - 1} rows)")


if __name__ == "__main__":
    main()
