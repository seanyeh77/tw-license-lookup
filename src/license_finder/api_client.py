"""HTTP client helpers for Taoyuan and New Taipei City license APIs."""

import time
import requests


def _create_session():
    """Create a requests session with retry and connection settings."""
    requests.adapters.DEFAULT_RETRIES = 5
    client = requests.session()
    client.headers["Connection"] = "close"
    client.keep_alive = False
    return client


def request_license_data_taoyuan(params: dict) -> dict:
    """
    Retrieve license data from the Taoyuan open-data API.

    Args:
        params: Query parameters including "d", "c", "Start", "執照類別", "核發執照字號".

    Returns:
        Parsed JSON response as a dict.

    Reference:
        https://building.tycg.gov.tw/opendata/docs/a1.html
    """
    client = _create_session()
    url = "http://building.tycg.gov.tw/opendata/OpenDataSearchUrl.do"
    resp = client.get(url, params=params, timeout=10)
    return resp.json()


def request_license_data_newtaipei(params: dict, *, max_retries: int = 3) -> dict:
    """
    Retrieve license data from the national cloud-based BM API.

    Includes automatic retry with exponential back-off for transient failures.
    Returns an empty dict if all attempts fail.
    """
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
