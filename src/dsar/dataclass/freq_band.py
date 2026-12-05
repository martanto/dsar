"""Frequency definitions for the two displacement-amplitude filter chains.

Example:
    >>> band = FrequencyBand(0.1, 4.5, 8.0)
    >>> band.corners
    4
"""

from dataclasses import dataclass


@dataclass
class FrequencyBand:
    """Define one highpass-integration-highpass-lowpass filter chain.

    Attributes:
        highpass_freq (float): Highpass cutoff in Hz before integration.
        bandpass_lower_freq (float): Highpass cutoff in Hz after integration.
        bandpass_higher_freq (float): Lowpass cutoff in Hz after integration.
        corners (int): Filter order for each filter, defaulting to four.

    Raises:
        ValueError: If a cutoff is negative, the upper cutoff is not greater
            than the lower cutoff, or ``corners`` is not positive.

    Example:
        >>> band = FrequencyBand(0.1, 4.5, 8.0, corners=2)
        >>> band.bandpass_higher_freq
        8.0
    """

    highpass_freq: float
    bandpass_lower_freq: float
    bandpass_higher_freq: float
    corners: int = 4
    _id: str | None = None

    def __str__(self) -> str:
        """Describe the cutoffs and filter order.

        Returns:
            str: Named frequency and corner settings.

        Example:
            >>> str(FrequencyBand(0.1, 4.5, 8.0)).startswith("FrequencyBand(")
            True
        """
        return f"FrequencyBand(highpass_freq={self.highpass_freq}, bandpass_lower_freq={self.bandpass_lower_freq}, bandpass_higher_freq={self.bandpass_higher_freq}, corners={self.corners})"

    def __post_init__(self):
        """Validate cutoffs and corners, then derive the internal identifier."""
        if self.highpass_freq < 0:
            raise ValueError("Highpass frequency must be non-negative.")
        if self.bandpass_lower_freq < 0:
            raise ValueError("Bandpass lower frequency must be non-negative.")
        if self.bandpass_higher_freq <= self.bandpass_lower_freq:
            raise ValueError(
                "Bandpass higher frequency must be greater than lower frequency."
            )
        if self.corners <= 0:
            raise ValueError("Corners must be a positive integer.")

        self._id = f"{self.highpass_freq}-{self.bandpass_lower_freq}-{self.bandpass_higher_freq}-{self.corners}"


@dataclass
class FrequencyBands:
    """Pair the numerator and denominator frequency-band definitions.

    Attributes:
        lower_band (FrequencyBand): Numerator displacement filter settings.
        higher_band (FrequencyBand): Denominator displacement filter settings.

    Example:
        >>> bands = FrequencyBands(
        ...     FrequencyBand(0.1, 4.5, 8.0), FrequencyBand(0.1, 8.0, 16.0)
        ... )
        >>> bands.lower_band.bandpass_higher_freq
        8.0
    """

    lower_band: FrequencyBand
    higher_band: FrequencyBand
