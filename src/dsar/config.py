"""Serialize DSAR settings and frequency bands as YAML or JSON.

Example:
    >>> config = DsarConfig(station="OJN")
    >>> config.to_dict()["lower_freq_band"]["bandpass_lower_freq"]
    4.5
"""

import os
import json
from typing import Any, Self, Literal
from datetime import datetime
from dataclasses import field, asdict, fields, replace, dataclass
from importlib.metadata import PackageNotFoundError, version as _pkg_version

import yaml

from dsar.utils import ensure_dir
from dsar.constants import LOWER_FREQ_BAND, HIGHER_FREQ_BAND
from dsar.dataclass import FrequencyBand


def _package_version() -> str:
    """Look up the installed ``dsar`` distribution version.

    Falls back to ``"0.0.0"`` when the distribution is not installed (e.g.
    a source checkout run without ``uv sync``) so downstream serialisation
    can still record configuration metadata.

    Returns:
        str: The installed package version, or ``"0.0.0"`` when unavailable.
    """
    try:
        return _pkg_version("dsar")
    except PackageNotFoundError:
        return "0.0.0"


@dataclass
class BaseConfig:
    """Store version and timestamp metadata for configuration snapshots.

    Attributes:
        version (str): Installed package version, or ``"0.0.0"`` if unavailable.
        saved_at (str): Local ISO creation timestamp, refreshed when saved.

    Example:
        >>> metadata = BaseConfig().to_dict()
    """

    version: str = field(default_factory=_package_version)
    saved_at: str = field(
        default_factory=lambda: datetime.now().isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict[str, Any]:
        """Serialize every field, including nested frequency-band dataclasses.

        Uses ``dataclasses.asdict`` to recursively serialize all fields.

        Returns:
            dict[str, Any]: A dictionary of recursively serialized field values.

        Example:
            >>> DsarConfig(station="OJN").to_dict()["station"]
            'OJN'
        """
        return asdict(self)

    def to_init_kwargs(self) -> dict[str, Any]:
        """Return configuration fields without persistence metadata.

        Remove persistence metadata while retaining configuration fields.

        Returns:
            dict[str, Any]: Serialized fields minus persistence metadata.

        Example:
            >>> "version" in BaseConfig().to_init_kwargs()
            False
        """
        d = self.to_dict()
        d.pop("version", None)
        d.pop("saved_at", None)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Construct a configuration from recognized field names.
        
        Unknown keys are ignored, and omitted fields keep their defaults.
        ``DsarConfig`` also reconstructs nested frequency-band dictionaries.
        
        Args:
            data (dict[str, Any]): Dictionary of field names to values.
        
        Returns:
            Self: A new instance populated from ``data``.
        
        Example:
            >>> DsarConfig.from_dict({"station": "OJN"}).station
            'OJN'
        """
        names = {f.name for f in fields(cls)}
        valid = {k: v for k, v in data.items() if k in names}
        return cls(**valid)


@dataclass
class DsarConfig(BaseConfig):
    """Persist constructor settings and both displacement filter definitions.

    Loading supplies defaults for omitted fields without checking archive
    existence or date ranges. ``DSAR.from_config()`` constructs the processor
    and applies the saved frequency bands.

    Attributes:
        version (str): Installed package version stored in this snapshot.
        saved_at (str): Local ISO creation or latest save timestamp.
        station (str): Station code.
        channel (str): Channel code.
        location (str): Location code.
        sds_dir (str): SDS archive root.
        start_date (str): Inclusive first archive date in ``YYYY-MM-DD`` format.
        end_date (str): Inclusive last archive date in ``YYYY-MM-DD`` format.
        channel_type (str): SDS data type, defaulting to ``"D"``.
        network (str): Network code, defaulting to ``"VG"``.
        window (str): Resampling interval, defaulting to ``"10min"``.
        lower_freq_band (FrequencyBand): Numerator filter definition.
        higher_freq_band (FrequencyBand): Denominator filter definition.
        minimum_completion_ratio (float): Required daily sample fraction.
        output_dir (str | None): Optional output root.
        root_dir (str | None): Optional anchor for relative output paths.
        overwrite (bool): Whether to recalculate existing daily CSVs.
        n_jobs (int): Worker request passed to the processor.
        verbose (bool): Whether to enable extra processing messages.

    Example:
        >>> config = DsarConfig(station="OJN", window="1min")
        >>> config.lower_freq_band.corners
        4
    """

    station: str = ""
    channel: str = ""
    location: str = ""
    sds_dir: str = ""
    start_date: str = ""
    end_date: str = ""
    channel_type: str = "D"
    network: str = "VG"
    window: str = "10min"
    lower_freq_band: FrequencyBand = field(
        default_factory=lambda: replace(LOWER_FREQ_BAND)
    )
    higher_freq_band: FrequencyBand = field(
        default_factory=lambda: replace(HIGHER_FREQ_BAND)
    )
    minimum_completion_ratio: float = 0.5
    output_dir: str | None = None
    root_dir: str | None = None
    overwrite: bool = False
    n_jobs: int = 1
    verbose: bool = False

    def __post_init__(self) -> None:
        """Reconstruct frequency bands supplied as serialized dictionaries."""
        for name in ("lower_freq_band", "higher_freq_band"):
            band = getattr(self, name)
            if isinstance(band, dict):
                setattr(self, name, FrequencyBand(**band))

    def to_init_kwargs(self) -> dict[str, Any]:
        """Return DSAR constructor arguments without metadata or band fields.

        Use ``DSAR.from_config()`` to restore both the constructor arguments
        and the frequency-band settings.

        Returns:
            dict[str, Any]: Keyword arguments accepted by ``DSAR.__init__``.

        Example:
            >>> config = DsarConfig(station="OJN")
            >>> config.to_init_kwargs()["station"]
            'OJN'
        """
        kwargs = super().to_init_kwargs()
        for name in ("lower_freq_band", "higher_freq_band"):
            kwargs.pop(name)
        return kwargs

    def save(self, path: str, fmt: Literal["yaml", "json"] | None = None) -> str:
        """Save settings and both bands, creating missing parent directories.

        Refresh ``saved_at`` using local time and infer YAML or JSON from
        the destination suffix. An existing file is overwritten.

        Args:
            path (str): Destination with a ``.yaml``, ``.yml``, or ``.json`` suffix.
            fmt (Literal["yaml", "json"] | None, optional): Explicit format,
                which must match the extension; defaults to inferring it.

        Returns:
            str: Destination path.

        Raises:
            ValueError: If the extension or explicit format is incompatible.
            OSError: If the destination cannot be created or written.

        Example:
            >>> from tempfile import TemporaryDirectory
            >>> with TemporaryDirectory() as directory:
            ...     path = DsarConfig(station="OJN").save(
            ...         os.path.join(directory, "config.json")
            ...     )
            ...     DsarConfig.load(path).station
            'OJN'
        """
        inferred = self._format(path)
        if fmt is not None and fmt != inferred:
            raise ValueError("Configuration format must match the file extension.")
        fmt = inferred
        ensure_dir(os.path.dirname(os.path.abspath(path)))
        self.saved_at = datetime.now().isoformat(timespec="seconds")
        data = self.to_dict()

        if fmt == "json":
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write("# DSAR configuration\n")
                yaml.safe_dump(
                    data,
                    f,
                    default_flow_style=False,
                    sort_keys=False,
                    allow_unicode=True,
                )

        return path

    @classmethod
    def load(cls, path: str) -> Self:
        """Load constructor settings and frequency bands from YAML or JSON.
        
        Infer the format from the suffix, ignore unknown fields, and use
        defaults for omitted fields. Empty YAML yields a default configuration.
        
        Args:
            path (str): Source file path (``.yaml``/``.yml`` or ``.json``).
        
        Returns:
            Self: Configuration with reconstructed frequency-band dataclasses.
        
        Raises:
            FileNotFoundError: If ``path`` does not exist.
            ValueError: If the extension is unsupported, JSON is invalid, or
                decoded content is not a mapping.
            yaml.YAMLError: If the YAML content is invalid.
            OSError: If the source file cannot be read.
        
        Example:
            >>> from tempfile import TemporaryDirectory
            >>> with TemporaryDirectory() as directory:
            ...     path = DsarConfig(window="1min").save(
            ...         os.path.join(directory, "config.yaml")
            ...     )
            ...     DsarConfig.load(path).window
            '1min'
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"Config file not found: {path}")

        fmt = cls._format(path)
        with open(path, encoding="utf-8") as f:
            if fmt == "json":
                data = json.load(f)
            else:
                data = yaml.safe_load(f)

        if data is not None and not isinstance(data, dict):
            raise ValueError(
                "Configuration must be a mapping of setting names to values."
            )
        return cls.from_dict({} if data is None else data)

    @staticmethod
    def _format(path: str) -> Literal["yaml", "json"]:
        """Infer YAML or JSON from a supported case-insensitive file suffix.

        Args:
            path (str): Configuration path ending in ``.yaml``, ``.yml``,
                or ``.json``.

        Returns:
            Literal["yaml", "json"]: Serialization format.

        Raises:
            ValueError: If the suffix is unsupported.
        """
        extension = os.path.splitext(path)[1].lower()
        if extension == ".json":
            return "json"
        if extension in {".yaml", ".yml"}:
            return "yaml"
        raise ValueError("Configuration path must end in .yaml, .yml, or .json.")
