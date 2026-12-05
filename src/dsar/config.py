import os
import json
from typing import Any, Self, Literal
from datetime import datetime
from dataclasses import field, asdict, fields, dataclass
from importlib.metadata import PackageNotFoundError, version as _pkg_version

import yaml

from dsar.utils import ensure_dir


def _package_version() -> str:
    """Resolve the installed ``dsar`` distribution version.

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
    """Store persistence metadata shared by configuration sections.

    Attributes:
        version (str): Installed package version, or ``"0.0.0"`` if unavailable.
        saved_at (str): Local ISO timestamp generated when the instance is created.

    Example:
        >>> metadata = BaseConfig().to_dict()
    """

    version: str = field(default_factory=_package_version)
    saved_at: str = field(
        default_factory=lambda: datetime.now().isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert this config section to a plain dictionary.

        Uses ``dataclasses.asdict`` to recursively serialize all fields.

        Returns:
            dict[str, Any]: A dictionary of recursively serialized field values.

        Example:
            >>> RsamConfig(station="OJN").to_dict()["station"]
            'OJN'
        """
        return asdict(self)

    def to_init_kwargs(self) -> dict[str, Any]:
        """Convert to a dict suitable for splatting into ``__init__``.

        Remove persistence metadata while retaining configuration fields.

        Returns:
            dict[str, Any]: Serialized fields minus persistence metadata.

        Example:
            >>> "version" in RsamConfig().to_init_kwargs()
            False
        """
        d = self.to_dict()
        d.pop("version", None)
        d.pop("saved_at", None)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Create an instance from a plain dictionary.

        Unknown keys are silently ignored so that older config files remain
        forward-compatible.

        Args:
            data (dict[str, Any]): Dictionary of field names to values.

        Returns:
            Self: A new instance populated from *data*.

        Example:
            >>> RsamConfig.from_dict({"station": "OJN"}).station
            'OJN'
        """
        names = {f.name for f in fields(cls)}
        valid = {k: v for k, v in data.items() if k in names}
        return cls(**valid)


@dataclass
class DsarConfig(BaseConfig):
    station: str = ""
    channel: str = ""
    location: str = ""
    sds_dir: str = ""
    start_date: str = ""
    end_date: str = ""
    channel_type: str = "D"
    network: str = "VG"
    window: str = "10min"
    metrics: str | list[str] | None = None
    minimum_completion_ratio: float = 0.5
    output_dir: str | None = None
    root_dir: str | None = None
    overwrite: bool = False
    n_jobs: int = 1
    verbose: bool = False

    def to_init_kwargs(self) -> dict[str, Any]:
        """Return constructor arguments without metadata or filter settings.

        Use ``RSAM.from_config(config)`` to also restore an enabled filter.

        Returns:
            dict[str, Any]: Arguments accepted by ``RSAM.__init__``.

        Example:
            >>> "filter_enabled" in RsamConfig().to_init_kwargs()
            False
        """
        kwargs = super().to_init_kwargs()
        for name in ("filter_enabled", "lower_freq", "higher_freq", "corners"):
            kwargs.pop(name)
        return kwargs

    def save(self, path: str, fmt: Literal["yaml", "json"] | None = None) -> str:
        """Save settings using the format indicated by the file extension.

        Args:
            path (str): Destination with a ``.yaml``, ``.yml``, or ``.json`` suffix.
            fmt (Literal["yaml", "json"] | None, optional): Explicit format,
                which must match the extension; defaults to inferring it.

        Returns:
            str: Destination path.

        Raises:
            ValueError: If the extension or explicit format is incompatible.

        Example:
            >>> config = RsamConfig(station="OJN")
            >>> path = config.save("output/config.json")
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
                f.write("# RSAM configuration\n")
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
        """Load RSAM settings from a YAML or JSON file.

        The format (YAML or JSON) is detected from the file extension.

        Args:
            path (str): Source file path (``.yaml``/``.yml`` or ``.json``).

        Returns:
            Self: Configuration with defaults for omitted fields.

        Raises:
            FileNotFoundError: If *path* does not exist.
            ValueError: If the extension is unsupported, JSON is invalid, or
                decoded content is not a mapping.
            yaml.YAMLError: If the YAML content is invalid.

        Example:
            >>> config = RsamConfig.load("output/config.json")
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
        extension = os.path.splitext(path)[1].lower()
        if extension == ".json":
            return "json"
        if extension in {".yaml", ".yml"}:
            return "yaml"
        raise ValueError("Configuration path must end in .yaml, .yml, or .json.")
