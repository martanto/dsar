"""Default LF (4.5-8 Hz) and HF (8-16 Hz) displacement filter settings.

Both bands use a 0.1 Hz highpass before integration and four filter corners.

Example:
    >>> from dsar.constants import LOWER_FREQ_BAND
    >>> LOWER_FREQ_BAND.bandpass_lower_freq
    4.5
"""

from dsar.dataclass import FrequencyBand


LOWER_FREQ_BAND = FrequencyBand(
    highpass_freq=0.1, bandpass_lower_freq=4.5, bandpass_higher_freq=8.0, corners=4
)


HIGHER_FREQ_BAND = FrequencyBand(
    highpass_freq=0.1, bandpass_lower_freq=8.0, bandpass_higher_freq=16.0, corners=4
)
