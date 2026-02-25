"""
license_finder — Look up building license data from Taoyuan and New Taipei City APIs.
"""

from .license_lookup import find_info
from .data import key_point, TownshipName_dict
from .api_client import request_license_data_taoyuan, request_license_data_newtaipei
from .compose import compose_query_string, COMPOSE_STRATEGIES

__all__ = [
    "find_info",
    "key_point",
    "TownshipName_dict",
    "request_license_data_taoyuan",
    "request_license_data_newtaipei",
    "compose_query_string",
    "COMPOSE_STRATEGIES",
]
