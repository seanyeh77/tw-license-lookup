# tw-license-lookup

A Python tool for batch querying building license data from Taoyuan City and New Taipei City open-data APIs. This tool automates license number composition, multi-strategy query matching, and parallel API requests to efficiently look up license details for large datasets.

## Overview

The tw-license-lookup addresses the challenge of matching building license records across government databases where license number formats vary significantly. Different eras, jurisdictions, and administrative changes result in over a dozen possible formats for the same logical license — this tool systematically tries each format to maximize match rates.

Key capabilities:
- Compose license query strings in 14 different format variations
- Query Taoyuan City and New Taipei City open-data APIs in parallel
- Process thousands of records with multiprocessing and batch checkpointing
- Automatically parse year, number, and keyword components from raw license strings
- Handle API failures gracefully with retry logic and exponential back-off

## Features

- **Multi-Strategy Matching**: 14 distinct query-string formats covering historical naming conventions, digit padding, and suffix variations
- **Parallel Processing**: Multiprocessing with automatic CPU core detection for high-throughput API queries
- **Batch Checkpointing**: Writes intermediate results every 1,000 rows to prevent data loss on long runs
- **Retry with Back-off**: Exponential back-off for transient API failures (connection drops, invalid JSON responses)
- **Incremental Processing**: Tracks query state per row to support resumable runs

## Get Started

### Prerequisites

Before you begin, ensure you have:
- [uv](https://docs.astral.sh/uv/getting-started/installation/) installed on your system. uv is an extremely fast Python package installer and resolver.
- Internet connection for querying government open-data APIs

### Installation

1. **Clone or navigate to the project:**
```bash
git clone git@gitlab.seanyeh77.com:seanyeh77/tw-license-lookup.git
cd tw-license-lookup
```

2. **Install all dependencies:**
```bash
uv sync
```

This will automatically create a virtual environment and install all required dependencies.

3. **Install package in editable mode (optional):**
```bash
uv pip install -e .
```

This allows you to import the module from anywhere in your project.

### Quick Start

Run a license lookup using the CLI script:

```bash
uv run scripts/run_lookup.py input.xlsx output.csv --columns 使照
```

This will:
1. Read the input file (CSV or Excel)
2. Parse license numbers to extract year, number, and keyword components
3. Try up to 14 query-string formats against the Taoyuan API
4. Query the New Taipei API with automatic 4/5-digit fallback
5. Write enriched results to the output CSV

## Architecture

The tool follows a modular design with clear separation of concerns:

- **`src/license_finder/data.py`**: Township and district constants
  - **`key_point`**: Township name → single-character code mapping (42 entries)
  - **`TownshipName_dict`**: Township name → city code ("桃" / "新") mapping

- **`src/license_finder/api_client.py`**: HTTP client helpers
  - **`request_license_data_taoyuan()`**: Query Taoyuan open-data API
  - **`request_license_data_newtaipei()`**: Query national cloud BM API with retry

- **`src/license_finder/compose.py`**: Query-string composition engine
  - **`compose_query_string()`**: Parameterized function replacing 17 original variants
  - **`COMPOSE_STRATEGIES`**: 14 strategy configs controlling format variations

- **`src/license_finder/license_lookup.py`**: Core pipeline
  - **`get_license_data()`**: Row-level API query dispatcher
  - **`find_info()`**: Main entry point — orchestrates parsing, composition, and batch querying

**Design Principles:**
- Single parameterized function + strategy table replaces copy-pasted code
- Modular decomposition for independent testing of each concern
- Type hints throughout for better code documentation
- Multiprocessing with batch checkpointing for reliability

## Usage

### Basic License Lookup

```bash
# Look up 使照 (usage license) data
uv run scripts/run_lookup.py data.xlsx output.csv --columns 使照

# Look up both 使照 and 建照 (building license)
uv run scripts/run_lookup.py data.xlsx output.csv --columns 使照 建照

# Specify a custom township column name
uv run scripts/run_lookup.py data.xlsx output.csv --columns 使照 --township-col 第三級行政區
```

### Using the Library Programmatically

Import and use the library in your own scripts:

```python
import pandas as pd
from license_finder import find_info

# Read input data
df = pd.read_excel("data.xlsx")

# Run license lookup
df = find_info(df, "output.csv", ["使照"], "第三級行政區")

# Results are saved to output.csv and returned as a DataFrame
print(f"Processed {len(df)} rows")
```

### Detecting API Availability

Probe which cities and years have data available:

```bash
uv run scripts/detect_cloudb.py
```

This scans year ranges (70–89) across 22 cities and outputs a pivot table to `test.csv`.

## Compose Strategies

The 14 query-string format strategies cover historical variations in license numbering:

| # | Year Format | District Char | Digit Padding | Suffix | Notes |
|---|-------------|--------------|---------------|--------|-------|
| 1 | `(year)` | `key_point` | 5 | — | Standard format |
| 2 | `(year)` | `key_point` | 4 | — | 4-digit variant |
| 3 | `(year)` | `"其"` | 5 | — | Generic district |
| 4 | `(year)` | `"工"` | 5 | — | Industrial district |
| 5 | `(year)` | none | 5 | — | No district, raw 號碼 |
| 6 | none | `key_point` | 5 | — | No year prefix |
| 7 | none | `key_point` | 4 | — | No year, 4-digit |
| 8 | `(year)` | none | 4 | — | No district, 4-digit |
| 9 | `(year)` | none | 5 | — | 建照 only |
| 10 | `(year)` | none | 4 | — | 建照 only, `執字第` |
| 11 | `year` | `key_point` | 5 | `號` | Bare year + suffix |
| 12 | `year` | `key_point` | 5 | — | Bare year |
| 13 | `year` | `key_point` | 4 | `號` | Bare year, 4-digit + suffix |
| 14 | `year` | `key_point` | 4 | — | Bare year, 4-digit |

## Project Structure

```
license_finder/
├── README.md                           # Project documentation
├── pyproject.toml                      # Python dependencies and project metadata
├── uv.lock                            # Dependency lock file
├── .python-version                     # Python version specification
├── .gitignore                          # Git ignore rules
│
├── src/                                # Source code directory
│   └── license_finder/                 # Main package
│       ├── __init__.py                 # Public API re-exports
│       ├── data.py                     # Township/district constants
│       │   ├── key_point               # Township → single-char code
│       │   └── TownshipName_dict       # Township → city code
│       ├── api_client.py               # HTTP client helpers
│       │   ├── request_license_data_taoyuan()
│       │   └── request_license_data_newtaipei()
│       ├── compose.py                  # Query-string composition
│       │   ├── compose_query_string()  # Parameterized compose function
│       │   └── COMPOSE_STRATEGIES      # 14 format configs
│       └── license_lookup.py           # Core lookup pipeline
│           ├── get_license_data()      # Row-level API dispatch
│           ├── find_info()             # Main entry point
│           └── _fetch_batch()          # Multiprocessing batch handler
│
├── scripts/                            # Standalone scripts
│   ├── detect_cloudb.py                # API availability probe
│   └── run_lookup.py                   # CLI entrypoint for lookups
│
└── test.csv                            # API availability probe output
```

## Dependencies

- **Data Processing**: `pandas` — DataFrame manipulation, CSV/Excel I/O
- **Numerical**: `numpy` — Array splitting for multiprocessing chunks
- **HTTP Requests**: `requests` — API queries with retry support
- **Build System**: `setuptools` — Package building and editable installs
- **Standard Library**: `multiprocessing`, `time`, `typing`

See [pyproject.toml](pyproject.toml) for the complete dependency list.

## Development Tools

### Code Linting
```bash
uv run ruff check .
```

### Type Checking
```bash
uv run mypy .
```

### Code Formatting
```bash
uv run ruff format .
```
