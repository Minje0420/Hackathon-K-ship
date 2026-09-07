"""Boundary for future extraction of P&ID, Isometric, WPS and BOM documents.

The demo consumes integrated JSON. It does not claim to parse original drawings.
"""
from .base import FutureInputAdapter, SourceInput
from .sample_json import SampleJSONAdapter

__all__ = ["FutureInputAdapter", "SourceInput", "SampleJSONAdapter"]
