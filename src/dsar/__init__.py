"""Calculate displacement seismic amplitude ratios from SDS archives.

Example:
    >>> from dsar import DSAR
"""

from importlib.metadata import version

from dsar.dsar import DSAR


__version__ = version("dsar")
__author__ = "Martanto"
__author_email__ = "martanto@live.com"
__license__ = "MIT"
__copyright__ = "Copyright (c) 2026, Martanto"
__url__ = "https://github.com/martanto/dsar"

__all__ = ["DSAR"]
