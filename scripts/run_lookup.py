#!/usr/bin/env python3
"""
Run a license lookup against the Taoyuan / New Taipei City open-data APIs.

Usage:
    uv run scripts/run_lookup.py INPUT_FILE OUTPUT_FILE [--columns 使照 建照]

Example:
    uv run scripts/run_lookup.py data.xlsx output.csv --columns 使照
"""

import argparse

import pandas as pd

from license_finder import find_info


def main():
    parser = argparse.ArgumentParser(description="License data lookup")
    parser.add_argument("input_file", help="Input CSV or Excel file")
    parser.add_argument("output_file", help="Output CSV path")
    parser.add_argument(
        "--columns",
        nargs="+",
        default=["使照"],
        help='License columns to look up (default: ["使照"])',
    )
    parser.add_argument(
        "--township-col",
        default="第三級行政區",
        help="Township column name (default: 第三級行政區)",
    )
    args = parser.parse_args()

    # Read input
    if args.input_file.endswith((".xlsx", ".xls")):
        df = pd.read_excel(args.input_file)
    else:
        df = pd.read_csv(args.input_file)

    # Run lookup
    df = find_info(df, args.output_file, args.columns, args.township_col)
    df.to_csv(args.output_file, index=False)
    print(f"Done — results written to {args.output_file}")


if __name__ == "__main__":
    main()
