from math import isfinite
from .config import LIMIT_MM, ASSESSMENT_MAX_HZ

class DataValidationError(ValueError):
    pass

def calculate_summary(samples: list[tuple[float, float]]) -> dict:
    if not samples:
        raise DataValidationError("CSV contains no measurement rows")
    for frequency, magnitude in samples:
        if not isfinite(frequency) or not isfinite(magnitude):
            raise DataValidationError("Frequency and magnitude must be finite numbers")
        if frequency < 0 or magnitude < 0:
            raise DataValidationError("Frequency and magnitude must be non-negative")
    frequencies = [x[0] for x in samples]
    if len(set(frequencies)) != len(frequencies):
        raise DataValidationError("Duplicate frequency samples are not allowed")
    samples = sorted(samples)
    full_peak = max(samples, key=lambda x: x[1])
    assessed = [x for x in samples if 0 <= x[0] <= ASSESSMENT_MAX_HZ]
    if not assessed:
        raise DataValidationError("No samples found in the required 0–50 Hz assessment range")
    assessed_peak = max(assessed, key=lambda x: x[1])
    return {
        "sample_count": len(samples),
        "peak_frequency_hz": full_peak[0],
        "peak_magnitude_mm": full_peak[1],
        "assessed_peak_frequency_hz": assessed_peak[0],
        "assessed_peak_magnitude_mm": assessed_peak[1],
        "assessment_status": "PASS" if assessed_peak[1] <= LIMIT_MM else "FAIL",
        "samples": samples,
    }
