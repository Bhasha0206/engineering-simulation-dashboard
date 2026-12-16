import pytest
from app.assessment import calculate_summary, DataValidationError

def test_assessment_uses_inclusive_50hz_and_threshold():
    result = calculate_summary([(0, 1), (50, 15), (50.1, 999)])
    assert result["assessment_status"] == "PASS"
    assert result["assessed_peak_magnitude_mm"] == 15
    assert result["peak_magnitude_mm"] == 999

def test_fails_only_when_assessed_peak_exceeds_limit():
    result = calculate_summary([(10, 4), (37.5, 15.01), (80, 2)])
    assert result["assessment_status"] == "FAIL"
    assert result["assessed_peak_frequency_hz"] == 37.5

def test_rejects_duplicate_frequency():
    with pytest.raises(DataValidationError, match="Duplicate"):
        calculate_summary([(10, 1), (10, 2)])

def test_rejects_negative_or_nonfinite_values():
    with pytest.raises(DataValidationError): calculate_summary([(-1, 2)])
    with pytest.raises(DataValidationError): calculate_summary([(1, float("nan"))])

def test_requires_assessment_samples():
    with pytest.raises(DataValidationError, match="0–50"):
        calculate_summary([(51, 2), (60, 4)])
