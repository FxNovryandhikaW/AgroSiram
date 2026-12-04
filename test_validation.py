"""Validasi otomatis mesin Fuzzy Sugeno AgroSiram (jalankan: pytest -v)."""

from __future__ import annotations

import math

import pytest

from fuzzy_engine import (
    MANUAL_CASES,
    VALIDATION_SCENARIOS,
    InputDomainError,
    alpha_per_output,
    categorize,
    compare_manual,
    explain_membership,
    fuzzify,
    infer,
    mu_basah,
    mu_kering,
    mu_lembab,
    mu_normal,
    mu_panas,
    mu_sejuk,
    relative_error_pct,
)

ABS_TOL = 1e-9

# Nilai acuan (golden values) hasil perhitungan manual
MANUAL_1_EXACT = 20.7143
MANUAL_2_EXACT = 8.8095

# (no, x, y, Z* diharapkan, kategori, aturan aktif)
EXPECTED_SCENARIOS = [
    (1, 15, 38, 25.00, "Lama", {"R3"}),
    (2, 85, 20, 5.00, "Singkat", {"R7"}),
    (3, 50, 29, 15.00, "Sedang", {"R5"}),
    (4, 35, 32, 20.71, "Lama", {"R2", "R3", "R5", "R6"}),
    (5, 60, 26, 8.81, "Singkat", {"R4", "R5", "R7", "R8"}),
    (6, 20, 21, 15.00, "Sedang", {"R1"}),
    (7, 25, 29, 25.00, "Lama", {"R2"}),
    (8, 50, 36, 15.00, "Sedang", {"R6"}),
    (9, 80, 37, 15.00, "Sedang", {"R9"}),
    (10, 40, 25, 13.10, "Sedang", {"R1", "R2", "R4", "R5"}),
]


def _alphas(x: float, y: float) -> dict[str, float]:
    """Peta Rule ID -> alpha untuk aturan yang aktif."""
    return {act.rule.rule_id: act.alpha for act in infer(x, y).fired}


# ---------------------------------------------------------------------------
# Kasus manual
# ---------------------------------------------------------------------------
def test_manual_case_1() -> None:
    result = infer(35, 32)
    assert round(result.z_star, 2) == 20.71
    assert relative_error_pct(result.z_star, MANUAL_1_EXACT) < 0.1
    assert result.memberships == pytest.approx(
        {"Kering": 0.5, "Lembab": 0.25, "Basah": 0.0,
         "Sejuk": 0.0, "Normal": 0.4, "Panas": 0.2}, abs=ABS_TOL)
    assert _alphas(35, 32) == pytest.approx({"R2": 0.4, "R3": 0.2, "R5": 0.25, "R6": 0.2})
    assert result.sum_alpha == pytest.approx(1.05)
    assert result.sum_alpha_z == pytest.approx(21.75)
    assert result.category == "Lama"


def test_manual_case_2() -> None:
    result = infer(60, 26)
    assert round(result.z_star, 2) == 8.81
    assert relative_error_pct(result.z_star, MANUAL_2_EXACT) < 0.1
    assert result.memberships == pytest.approx(
        {"Kering": 0.0, "Lembab": 0.5, "Basah": 0.25,
         "Sejuk": 0.2, "Normal": 0.4, "Panas": 0.0}, abs=ABS_TOL)
    assert _alphas(60, 26) == pytest.approx({"R4": 0.2, "R5": 0.4, "R7": 0.2, "R8": 0.25})
    assert result.sum_alpha == pytest.approx(1.05)
    assert result.sum_alpha_z == pytest.approx(9.25)
    assert result.category == "Singkat"


def test_case_10_details() -> None:
    result = infer(40, 25)
    assert _alphas(40, 25) == pytest.approx({"R1": 0.25, "R2": 0.2, "R4": 0.4, "R5": 0.2})
    assert result.sum_alpha == pytest.approx(1.05)
    assert result.sum_alpha_z == pytest.approx(13.75)


def test_manual_comparison_valid() -> None:
    comparisons = compare_manual()
    assert len(comparisons) == len(MANUAL_CASES) == 2
    for comp in comparisons:
        assert comp.error_pct < 1.0
        assert comp.is_valid


# ---------------------------------------------------------------------------
# 10 data uji
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("no, x, y, z_expected, category, fired", EXPECTED_SCENARIOS)
def test_validation_scenarios(no: int, x: float, y: float, z_expected: float,
                              category: str, fired: set[str]) -> None:
    result = infer(x, y)
    assert result.z_star == pytest.approx(z_expected, abs=0.01)
    assert result.category == category
    assert {act.rule.rule_id for act in result.fired} == fired


def test_scenarios_match_engine_data() -> None:
    assert [(s.no, s.moisture, s.temperature) for s in VALIDATION_SCENARIOS] == [
        (no, x, y) for no, x, y, *_ in EXPECTED_SCENARIOS]


# ---------------------------------------------------------------------------
# Titik batas fungsi keanggotaan
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("x, kering, lembab, basah", [
    (25, 1.0, 0.0, 0.0),
    (30, 0.75, 0.0, 0.0),
    (45, 0.0, 0.75, 0.0),
    (50, 0.0, 1.0, 0.0),
    (55, 0.0, 0.75, 0.0),
    (70, 0.0, 0.0, 0.75),
    (75, 0.0, 0.0, 1.0),
])
def test_moisture_boundaries(x: float, kering: float, lembab: float, basah: float) -> None:
    assert mu_kering(x) == pytest.approx(kering, abs=ABS_TOL)
    assert mu_lembab(x) == pytest.approx(lembab, abs=ABS_TOL)
    assert mu_basah(x) == pytest.approx(basah, abs=ABS_TOL)


@pytest.mark.parametrize("y, sejuk, normal, panas", [
    (22, 1.0, 0.0, 0.0),
    (24, 0.6, 0.0, 0.0),
    (27, 0.0, 0.6, 0.0),
    (29, 0.0, 1.0, 0.0),
    (31, 0.0, 0.6, 0.0),
    (34, 0.0, 0.0, 0.6),
    (36, 0.0, 0.0, 1.0),
])
def test_temperature_boundaries(y: float, sejuk: float, normal: float, panas: float) -> None:
    assert mu_sejuk(y) == pytest.approx(sejuk, abs=ABS_TOL)
    assert mu_normal(y) == pytest.approx(normal, abs=ABS_TOL)
    assert mu_panas(y) == pytest.approx(panas, abs=ABS_TOL)


def test_memberships_within_unit_interval() -> None:
    for x in range(0, 101):
        for y10 in range(150, 451, 5):
            assert all(0.0 <= mu <= 1.0 for mu in fuzzify(x, y10 / 10).values())


# ---------------------------------------------------------------------------
# Cakupan seluruh domain
# ---------------------------------------------------------------------------
def test_full_domain_coverage() -> None:
    for x in range(0, 101):
        for step in range(0, 61):
            y = 15 + step * 0.5
            result = infer(x, y)
            assert result.sum_alpha > 0, f"sum alpha = 0 pada ({x}, {y})"
            assert 5.0 - ABS_TOL <= result.z_star <= 25.0 + ABS_TOL


# ---------------------------------------------------------------------------
# Kategori
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("z, category", [
    (5.0, "Singkat"), (9.99, "Singkat"), (10.0, "Sedang"), (15.0, "Sedang"),
    (20.0, "Sedang"), (20.01, "Lama"), (25.0, "Lama"),
])
def test_categorize(z: float, category: str) -> None:
    assert categorize(z) == category


# ---------------------------------------------------------------------------
# Validasi input dan penjelasan rumus
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("x, y", [(-1, 30), (101, 30), (50, 14.9), (50, 45.1),
                                  (math.nan, 30), (50, math.inf), ("abc", 30)])
def test_invalid_inputs_rejected(x: object, y: object) -> None:
    with pytest.raises(InputDomainError):
        infer(x, y)  # type: ignore[arg-type]


def test_domain_edges_accepted() -> None:
    for x, y in [(0, 15), (100, 45), (0, 45), (100, 15)]:
        assert 5.0 <= infer(x, y).z_star <= 25.0


def test_alpha_per_output() -> None:
    totals = alpha_per_output(infer(35, 32))
    assert totals == pytest.approx({"Singkat": 0.0, "Sedang": 0.45, "Lama": 0.6})


def test_explain_membership() -> None:
    assert explain_membership("Kering", 35) == "(45 − 35) / 20 = 0.5"
    assert explain_membership("Panas", 32) == "(32 − 31) / 5 = 0.2"
    assert explain_membership("Basah", 35).startswith("0")
    assert explain_membership("Sejuk", 20).startswith("1")
