"""
Core license lookup pipeline.

Provides `find_info` — the main entry point for looking up license data
from Taoyuan and New Taipei City open-data APIs.
"""

import time
import multiprocessing as mp

import numpy as np
import pandas as pd
from typing import cast

from .api_client import request_license_data_taoyuan, request_license_data_newtaipei
from .compose import compose_query_string, COMPOSE_STRATEGIES
from .data import TownshipName_dict


# ---------------------------------------------------------------------------
# Row-level data retrieval
# ---------------------------------------------------------------------------


def get_license_data(row, Scolumn: str, TownshipName: str):
    """Fetch license details for a single row from the appropriate API."""
    if pd.isna(row[f"{Scolumn}查詢字串"]):
        row[f"{Scolumn}查詢狀態"] += 1
        return row

    city = TownshipName_dict.get(row[TownshipName][:-1], None)

    if city == "桃":
        params = {
            "d": "OPENDATA",
            "c": "BUILDLIC",
            "Start": 1,
            "執照類別": "使用執照" if Scolumn == "使照" else "建造執照",
            "核發執照字號": row[f"{Scolumn}查詢字串"],
        }
        try:
            data = request_license_data_taoyuan(params)
            if len(data["data"]):
                data = dict(data["data"][0])
                row["騎樓"] = 1 if "騎樓" in str(data["樓層概要"]) else 0
                row["突出物"] = 1 if "突出物" in str(data["樓層概要"]) else 0
                del data["樓層概要"]
                del data["地號"]
                del data["門牌"]
                del data["_id"]
                for k, v in data.items():
                    if isinstance(v, str):
                        row[k] = v.replace("\n", "")
                    else:
                        row[k] = v
        except Exception as e:
            print(f"Error processing row {row.name}: {e}")

    elif city == "新":
        params = {
            "Start": 1,
            "year": row[f"{Scolumn}年份"],
            "city": row["縣市別"],
            "lickind": "使用執照" if Scolumn == "使照" else "建造執照",
            "licno1": str(row[f"{Scolumn}數字"]).zfill(5),
        }
        try:
            data = request_license_data_newtaipei(params)
            if "BmLicData" not in data:
                params = {
                    "Start": 1,
                    "year": row[f"{Scolumn}年份"],
                    "city": row["縣市別"],
                    "lickind": "使用執照" if Scolumn == "使照" else "建造執照",
                    "licno1": str(row[f"{Scolumn}數字"]).zfill(4),
                }
                data = request_license_data_newtaipei(params)
            if "BmLicData" in data:
                if isinstance(data["BmLicData"], dict):
                    data["BmLicData"] = [data["BmLicData"]]
                for _data in data["BmLicData"]:
                    if _data["執照號碼_類別"] == Scolumn and len(_data["地址"]) > 0:
                        for x, y in _data.items():
                            while isinstance(y, list) or isinstance(y, dict):
                                if isinstance(y, list):
                                    y = y[0]
                                if isinstance(y, dict):
                                    for k, v in y.items():
                                        row[k] = v.replace("\n", "")
                                    break
                            if not isinstance(y, dict):
                                row[x] = y.replace("\n", "")
                        break
        except Exception as e:
            print(f"Error processing row {row.name}: {e}")

    row[f"{Scolumn}查詢狀態"] += 1
    return row


# ---------------------------------------------------------------------------
# Batch processing helpers
# ---------------------------------------------------------------------------


def _process_chunk(
    chunk: pd.DataFrame, Scolumn: str, TownshipName: str
) -> pd.DataFrame:
    """Apply ``get_license_data`` to every row in *chunk*."""
    result = chunk.apply(get_license_data, axis=1, args=(Scolumn, TownshipName))
    return cast(pd.DataFrame, result)


def _fetch_batch(
    df: pd.DataFrame,
    Scolumn: str,
    state: int,
    output_path: str,
    TownshipName: str,
) -> pd.DataFrame:
    """
    Process unfinished rows in *df* using multiprocessing, writing
    intermediate results to *output_path* every 1000 rows.
    """
    t = 0
    print(len(df))
    while True:
        if "變更設計次數" in df.columns:
            mask = (
                (df[f"{Scolumn}查詢狀態"] == state - 1)
                & (pd.isna(df["變更設計次數"]))
                & (pd.notna(df[f"{Scolumn}查詢字串"]))
            )
        else:
            mask = (df[f"{Scolumn}查詢狀態"] == state - 1) & (
                pd.notna(df[f"{Scolumn}查詢字串"])
            )
        print(len(df[mask]))
        if len(df[mask]) == 0:
            break

        start = time.time()
        filtered_df = df[mask].head(1000)

        cpu_count = min(mp.cpu_count(), len(filtered_df))
        chunks = np.array_split(filtered_df, cpu_count)

        pool = mp.Pool()
        async_results = [
            pool.apply_async(_process_chunk, args=(chunk, Scolumn, TownshipName))
            for chunk in chunks
        ]
        pool.close()
        pool.join()

        results = []
        for ar in async_results:
            try:
                results.append(ar.get())
            except Exception as e:
                print(f"Error in worker process: {e}")
                continue

        if not results:
            return df

        for result_df in results:
            for col in result_df.columns:
                if col not in df.columns:
                    df[col] = None
            df.update(result_df)

        df = df.replace({np.nan: None, "": None})
        df = df.dropna(how="all")
        df = df.drop_duplicates()
        df.to_csv(output_path, index=False)
        print(t, time.time() - start)
        t += 1

    df.to_csv(output_path, index=False)
    return df


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def find_info(
    df: pd.DataFrame,
    output_path: str,
    Scolumns: list[str] | str = ["使照", "建照"],
    TownshipName: str = "第三級行政區",
) -> pd.DataFrame:
    """
    查找並處理指定的 DataFrame 資訊。

    Args:
        df: 輸入的資料框。
        output_path: 輸出文件的路徑。
        Scolumns: 需要查找的列名稱，預設為 ``["使照", "建照"]``。
        TownshipName: 行政區名稱，預設為 ``"第三級行政區"``。

    Returns:
        處理後的 DataFrame。
    """
    if isinstance(Scolumns, str):
        Scolumns = [Scolumns]

    for Scolumn in Scolumns:
        if f"{Scolumn}號碼" not in df.columns:
            raise ValueError(f"{Scolumn}號碼 not in df")
        if f"{Scolumn}日期" not in df.columns:
            raise ValueError(f"{Scolumn}日期 not in df")

        df[f"{Scolumn}號碼"] = df[f"{Scolumn}號碼"].str.replace(
            r"[ \（\）]", "", regex=True
        )

        # --- 年份 ---
        if f"{Scolumn}年份" not in df.columns:
            if Scolumn == "使照":
                df.loc[df[f"{Scolumn}日期"].notna(), f"{Scolumn}年份"] = (
                    cast(
                        pd.Series,
                        df.loc[df[f"{Scolumn}日期"].notna(), f"{Scolumn}日期"],
                    )
                    .apply(
                        lambda x: (
                            int(x.split("/")[0])
                            if isinstance(x, str) and "/" in x
                            else pd.to_datetime(x, errors="coerce").year - 1911
                            if pd.to_datetime(x, errors="coerce") is not pd.NaT
                            else pd.NA
                        )
                    )
                    .astype("Int16")
                )
            else:
                df[f"{Scolumn}年份"] = None
            pattern_year = r"(?:^|\()(\d{2,3})(?!號|\d|[?]|$|[-].+)"
            mask_year = df[f"{Scolumn}號碼"].str.contains(pattern_year)
            df.loc[df[f"{Scolumn}年份"].isna() & mask_year, f"{Scolumn}年份"] = (
                cast(
                    pd.Series,
                    df.loc[df[f"{Scolumn}年份"].isna() & mask_year, f"{Scolumn}號碼"],
                )
                .str.findall(pattern_year)
                .str[0]
            )

        # --- 數字 ---
        if f"{Scolumn}數字" not in df.columns:
            pattern_num = r"(?<!^)(?<![(0])(\d*[-]?\d+)(?=號|$|[?]|[-])"
            df[f"{Scolumn}數字"] = (
                df[f"{Scolumn}號碼"]
                .str.extract(pattern_num, expand=False)
                .astype(str)
                .replace({"nan": None, "None": None})
            )
            df[f"{Scolumn}數字"] = df[f"{Scolumn}數字"].str.split(".").str[0]

        # --- 關鍵字 ---
        if f"{Scolumn}關鍵字" not in df.columns:
            pattern_keyword = r"(工建|建管|都建|都施|工健)"
            df[f"{Scolumn}關鍵字"] = df[f"{Scolumn}號碼"].str.extract(
                pattern_keyword, expand=False
            )
            df[f"{Scolumn}關鍵字"].replace({"工健": "工建"}, inplace=True)

        # --- 查詢狀態 / 查詢字串 ---
        if f"{Scolumn}查詢狀態" not in df.columns:
            df[f"{Scolumn}查詢狀態"] = 0
        if f"{Scolumn}查詢字串" not in df.columns:
            df[f"{Scolumn}查詢字串"] = None

        df_taoyuan = cast(pd.DataFrame, df[df["縣市別"] == "桃園市"])
        df_newtaipei = cast(pd.DataFrame, df[df["縣市別"] == "新北市"])

        # --- Taoyuan: loop through compose strategies ---
        if len(df_taoyuan):
            for i, strategy in enumerate(COMPOSE_STRATEGIES, start=1):
                df_taoyuan = cast(
                    pd.DataFrame,
                    df_taoyuan[df_taoyuan.columns].apply(
                        compose_query_string,
                        args=(Scolumn, TownshipName),
                        axis=1,
                        **strategy,
                    ),
                )
                df_taoyuan = df_taoyuan.replace({np.nan: None, "": None})
                df_taoyuan = _fetch_batch(
                    df_taoyuan, Scolumn, i, output_path, TownshipName
                )
                print(f"state{i} finish")

        # --- New Taipei ---
        if len(df_newtaipei):
            df_newtaipei[f"{Scolumn}查詢字串"] = ""
            df_newtaipei = _fetch_batch(
                df_newtaipei, Scolumn, 1, output_path, TownshipName
            )
            print("state1 finish(taipei)")

        # --- merge results back ---
        if len(df_taoyuan):
            for col in df_taoyuan.columns:
                if col not in df.columns:
                    df[col] = None
            df.update(df_taoyuan)

        if len(df_newtaipei):
            for col in df_newtaipei.columns:
                if col not in df.columns:
                    df[col] = None
            df.update(df_newtaipei)

        df.to_csv(output_path, index=False)
    return df
