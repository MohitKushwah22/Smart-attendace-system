"""
General utility helpers.
"""
import os
import logging

logger = logging.getLogger(__name__)


def ensure_directory(path):
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)
    return path
