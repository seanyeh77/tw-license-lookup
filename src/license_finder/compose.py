"""
Query-string composition for license number lookups.

Provides a single parameterized `compose_query_string` function plus a table
of 14 strategy configs (`COMPOSE_STRATEGIES`) that together replace the
original 17 copy-pasted `compose_info` functions.
"""

import pandas as pd

from .data import key_point, TownshipName_dict


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _get_city_prefix(city: str, year: int | None, keyword: str) -> str:
    """Build the city-office prefix (桃縣工建 / 桃市都建 / etc.) for Taoyuan."""
    if city != "桃":
        return ""
    if year is not None and year < 104:
        return "桃縣建管" if keyword == "建管" else "桃縣工建"
    else:
        return "桃市都施" if keyword == "都施" else "桃市都建"


def _get_city_prefix_no_year(keyword: str) -> str:
    """Variant used when year is not available (原法九 / 法十)."""
    parts = ""
    if keyword == "建管":
        parts += "桃縣建管"
    else:
        parts += "桃縣工建"
    if keyword == "都施":
        parts += "桃市都施"
    else:
        parts += "桃市都建"
    return parts


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def compose_query_string(
    row,
    Scolumn: str,
    TownshipName: str,
    *,
    year_fmt: str = "paren",
    requires_year: bool = True,
    num_field: str = "數字",
    num_pad: int = 5,
    district_char: str | None = "key_point",
    suffix: str = "",
    build_license_word: str = "執照字第",
    skip_usage_license: bool = False,
):
    """
    Unified compose function that replaces compose_info1 – compose_info17.

    Parameters
    ----------
    year_fmt : "paren" → ``(year)``, "bare" → ``year``, "none" → omitted.
    requires_year : Whether a missing year should short-circuit.
    num_field : Column suffix to read the number from ("數字" or "號碼").
    num_pad : Zero-fill width for the number portion.
    district_char : "key_point" uses the ``key_point`` dict, a literal string
        like "其" / "工" is inserted directly, ``None`` omits it.
    suffix : Appended after the padded number (e.g. "號").
    build_license_word : The license type word used for 建照.
    skip_usage_license : If True, return the row unchanged when ``Scolumn == "使照"``.
    """
    # --- early-return guards ---
    if pd.notna(row["變更設計次數"]):
        return row
    if skip_usage_license and Scolumn == "使照":
        return row

    township = row[TownshipName][:-1]

    if requires_year:
        if (
            pd.isna(row[f"{Scolumn}年份"])
            or pd.isna(row[f"{Scolumn}數字"])
            or township not in key_point
        ):
            row[f"{Scolumn}查詢字串"] = None
            return row
    else:
        if pd.isna(row[f"{Scolumn}數字"]) or township not in key_point:
            row[f"{Scolumn}查詢字串"] = None
            return row

    year = int(row[f"{Scolumn}年份"]) if pd.notna(row[f"{Scolumn}年份"]) else None
    num = str(row[f"{Scolumn}{num_field}"])
    keyword = row[f"{Scolumn}關鍵字"] if pd.notna(row[f"{Scolumn}關鍵字"]) else ""
    city = TownshipName_dict.get(township, None)

    # --- year prefix ---
    if year_fmt == "paren" and year is not None:
        compose_str = f"({year})"
    elif year_fmt == "bare" and year is not None:
        compose_str = f"{year}"
    else:
        compose_str = ""

    # --- city-office prefix ---
    if city == "桃":
        if requires_year and year is not None:
            compose_str += _get_city_prefix(city, year, keyword)
        else:
            compose_str += _get_city_prefix_no_year(keyword)

    # --- district char before license word (新北) ---
    if city == "新":
        if district_char == "key_point":
            compose_str += key_point[township]
        elif district_char is not None:
            compose_str += district_char

    # --- license word ---
    if Scolumn == "使照":
        compose_str += "使字第"
    elif Scolumn == "建照":
        compose_str += build_license_word

    # --- district char after license word (桃園) ---
    if city == "桃":
        if district_char == "key_point":
            compose_str += key_point[township]
        elif district_char is not None:
            compose_str += district_char

    # --- padded number + optional suffix ---
    compose_str += num.zfill(num_pad)
    compose_str += suffix

    row[f"{Scolumn}查詢字串"] = compose_str
    return row


# 14 strategy configs (原法5/6/7 與法1 完全相同，已合併移除).
COMPOSE_STRATEGIES: list[dict] = [
    # 法一: (year) + district(key_point) + 5碼
    dict(),
    # 法二: (year) + district(key_point) + 4碼
    dict(num_pad=4),
    # 法三: (year) + district("其") + 5碼
    dict(district_char="其"),
    # 法四: (year) + district("工") + 5碼
    dict(district_char="工"),
    # 法五(原法八): (year) + no district + 5碼, num from 號碼
    dict(district_char=None, num_field="號碼"),
    # 法六(原法九): no year + district(key_point) + 5碼
    dict(year_fmt="none", requires_year=False),
    # 法七(原法十): no year + district(key_point) + 4碼
    dict(year_fmt="none", requires_year=False, num_pad=4),
    # 法八(原法十一): (year) + no district + 4碼
    dict(district_char=None, num_pad=4),
    # 法九(原法十二): (year) + no district + 5碼, 建照 only
    dict(district_char=None, skip_usage_license=True),
    # 法十(原法十三): (year) + no district + 4碼, 建照 only, 建照word="執字第"
    dict(
        district_char=None,
        num_pad=4,
        skip_usage_license=True,
        build_license_word="執字第",
    ),
    # 法十一(原法十四): bare year + district(key_point) + 5碼 + 號
    dict(year_fmt="bare", suffix="號"),
    # 法十二(原法十五): bare year + district(key_point) + 5碼
    dict(year_fmt="bare"),
    # 法十三(原法十六): bare year + district(key_point) + 4碼 + 號
    dict(year_fmt="bare", num_pad=4, suffix="號"),
    # 法十四(原法十七): bare year + district(key_point) + 4碼
    dict(year_fmt="bare", num_pad=4),
]
