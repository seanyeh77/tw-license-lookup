#!/usr/bin/env python3
"""
Detect which cities/years have license data available in the national cloud API.

Outputs results to ``test.csv`` as a pivot table.
"""

import os
import time

import pandas as pd
import requests


def request_license_data_newtaipei(params: dict, *, max_retries: int = 3) -> dict:
    """Query the cloud BM API with automatic retry."""
    requests.adapters.DEFAULT_RETRIES = 5
    client = requests.session()
    url = "https://cloudbm.nlma.gov.tw/EIX/RSAPI/V1/opendata/bmlic"
    for attempt in range(max_retries):
        try:
            resp = client.get(url, params=params, timeout=30)
            return resp.json()
        except (
            requests.exceptions.JSONDecodeError,
            requests.exceptions.RequestException,
        ) as e:
            print(f"  Retry {attempt + 1}/{max_retries} — {e}")
            if attempt < max_retries - 1:
                time.sleep(2**attempt)
    return {}


CITIES = [
    "臺北市",
    "高雄市",
    "宜蘭縣",
    "新北市",
    "桃園市",
    "新竹市",
    "新竹縣",
    "苗栗縣",
    "臺中市",
    "彰化縣",
    "南投縣",
    "雲林縣",
    "嘉義市",
    "嘉義縣",
    "臺南市",
    "基隆市",
    "屏東縣",
    "花蓮縣",
    "臺東縣",
    "澎湖縣",
    "連江縣",
    "金門縣",
]

LICENSE_NUMBERS = [
    "00001",
    "00010",
    "00020",
    "00030",
    "00040",
    "00050",
    "00060",
    "00070",
    "00080",
    "00090",
    "00100",
    "0001",
    "0010",
    "0020",
    "0030",
    "0040",
    "0050",
    "0060",
    "0070",
    "0080",
    "0090",
    "0100",
]


def main():
    year_range = range(70, 90)
    years = list(year_range)

    if os.path.exists("test.csv"):
        df_pivot = pd.read_csv("test.csv", index_col=0)
        df_pivot.columns = df_pivot.columns.astype(int)
        for city in CITIES:
            if city not in df_pivot.index:
                df_pivot.loc[city] = 0
        for year in years:
            if year not in df_pivot.columns:
                df_pivot[year] = 0
        df_pivot = df_pivot.sort_index().sort_index(axis=1)
    else:
        df = pd.DataFrame(
            [(city, year) for city in CITIES for year in years],
            columns=["city", "year"],
        )
        df["count"] = 0
        df_pivot = df.pivot_table(
            index="city", columns="year", values="count", aggfunc="sum", fill_value=0
        )

    print(df_pivot)

    for lic in LICENSE_NUMBERS:
        for i in year_range:
            for city in CITIES:
                if df_pivot.loc[city, i] == 1:
                    continue
                print(f"year: {i}, city: {city}")
                params = {
                    "Start": 1,
                    "year": i,
                    "city": city,
                    "lickind": "使用執照",
                    "licno1": lic,
                }
                try:
                    data = request_license_data_newtaipei(params)
                except Exception as e:
                    print(f"  Skipping year={i}, city={city}: {e}")
                    continue

                if "BmLicData" in data:
                    if isinstance(data["BmLicData"], dict):
                        data["BmLicData"] = [data["BmLicData"]]
                    for _data in data["BmLicData"]:
                        print(data)
                        if "執照類別" in _data and "使照" in _data["執照類別"]:
                            print(f"year: {i}, city: {city} has data")
                            df_pivot.loc[city, i] = 1
                            break
                        if (
                            "執照號碼_類別" in _data
                            and "使照" in _data["執照號碼_類別"]
                        ):
                            print(f"year: {i}, city: {city} has data")
                            df_pivot.loc[city, i] = 1
                            break
                else:
                    print(f"year: {i}, city: {city} has no data")
                    df_pivot.loc[city, i] = 0
            print(df_pivot)
            df_pivot.to_csv("test.csv")


if __name__ == "__main__":
    main()
