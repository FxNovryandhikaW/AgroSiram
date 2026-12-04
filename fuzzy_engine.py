"""Mesin inferensi Fuzzy Sugeno Orde-0 untuk AgroSiram.

Modul ini murni berisi logika (tanpa Streamlit/Plotly/Matplotlib) sehingga
dapat diuji otomatis dan dipakai bersama oleh UI, grafik, serta dokumen.

Alur: validasi input -> fuzzifikasi -> evaluasi 9 aturan (AND = MIN)
-> defuzzifikasi Weighted Average Z* = sum(alpha*z) / sum(alpha) -> kategori.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

MembershipFn = Callable[[float], float]

ALPHA_EPS = 1e-9          # ambang aturan dianggap aktif (fired)
VALID_ERROR_LIMIT = 1.0   # batas galat validasi (%)

OUTPUT_CONSTANTS: dict[str, float] = {"Singkat": 5.0, "Sedang": 15.0, "Lama": 25.0}


# ---------------------------------------------------------------------------
# Kesalahan dengan pesan ramah
# ---------------------------------------------------------------------------
class AgroSiramError(Exception):
    """Kesalahan dasar AgroSiram; pesannya aman ditampilkan ke pengguna."""


class InputDomainError(AgroSiramError, ValueError):
    """Input berada di luar semesta pembicaraan atau bukan angka."""


class InferenceError(AgroSiramError):
    """Inferensi tidak dapat dilakukan (misalnya tidak ada aturan aktif)."""


# ---------------------------------------------------------------------------
# Bentuk dasar fungsi keanggotaan
# ---------------------------------------------------------------------------
def shoulder_left(v: float, a: float, b: float) -> float:
    """Bahu kiri: 1 jika v <= a; (b - v)/(b - a) jika a < v < b; 0 jika v >= b."""
    if v <= a:
        return 1.0
    if v < b:
        return (b - v) / (b - a)
    return 0.0


def triangle(v: float, a: float, b: float, c: float) -> float:
    """Segitiga: 0 di luar (a, c); (v - a)/(b - a) jika a < v <= b; (c - v)/(c - b) jika b < v < c."""
    if v <= a or v >= c:
        return 0.0
    if v <= b:
        return (v - a) / (b - a)
    return (c - v) / (c - b)


def shoulder_right(v: float, a: float, b: float) -> float:
    """Bahu kanan: 0 jika v <= a; (v - a)/(b - a) jika a < v < b; 1 jika v >= b."""
    if v <= a:
        return 0.0
    if v < b:
        return (v - a) / (b - a)
    return 1.0


@dataclass(frozen=True)
class SetShape:
    """Parameter bentuk himpunan fuzzy: jenis kurva dan titik-titik sudutnya."""

    kind: str                   # "bahu_kiri" | "segitiga" | "bahu_kanan"
    points: tuple[float, ...]


SET_SHAPES: dict[str, SetShape] = {
    "Kering": SetShape("bahu_kiri", (25, 45)),
    "Lembab": SetShape("segitiga", (30, 50, 70)),
    "Basah": SetShape("bahu_kanan", (55, 75)),
    "Sejuk": SetShape("bahu_kiri", (22, 27)),
    "Normal": SetShape("segitiga", (24, 29, 34)),
    "Panas": SetShape("bahu_kanan", (31, 36)),
}

SHAPE_LABEL: dict[str, str] = {
    "bahu_kiri": "Bahu kiri",
    "segitiga": "Segitiga",
    "bahu_kanan": "Bahu kanan",
}


# ---------------------------------------------------------------------------
# Fungsi keanggotaan per himpunan
# ---------------------------------------------------------------------------
def mu_kering(x: float) -> float:
    """Kelembaban Kering: 1 (x<=25), (45-x)/20 (25<x<45), 0 (x>=45)."""
    return shoulder_left(x, *SET_SHAPES["Kering"].points)


def mu_lembab(x: float) -> float:
    """Kelembaban Lembab: 0 (x<=30 / x>=70), (x-30)/20 (30<x<=50), (70-x)/20 (50<x<70)."""
    return triangle(x, *SET_SHAPES["Lembab"].points)


def mu_basah(x: float) -> float:
    """Kelembaban Basah: 0 (x<=55), (x-55)/20 (55<x<75), 1 (x>=75)."""
    return shoulder_right(x, *SET_SHAPES["Basah"].points)


def mu_sejuk(y: float) -> float:
    """Suhu Sejuk: 1 (y<=22), (27-y)/5 (22<y<27), 0 (y>=27)."""
    return shoulder_left(y, *SET_SHAPES["Sejuk"].points)


def mu_normal(y: float) -> float:
    """Suhu Normal: 0 (y<=24 / y>=34), (y-24)/5 (24<y<=29), (34-y)/5 (29<y<34)."""
    return triangle(y, *SET_SHAPES["Normal"].points)


def mu_panas(y: float) -> float:
    """Suhu Panas: 0 (y<=31), (y-31)/5 (31<y<36), 1 (y>=36)."""
    return shoulder_right(y, *SET_SHAPES["Panas"].points)


@dataclass(frozen=True)
class FuzzyVariable:
    """Variabel input fuzzy beserta semesta pembicaraan dan himpunannya."""

    key: str
    label: str
    unit: str
    symbol: str
    domain: tuple[float, float]
    sets: dict[str, MembershipFn]


MOISTURE = FuzzyVariable(
    key="kelembaban",
    label="Kelembaban Tanah",
    unit="%",
    symbol="x",
    domain=(0.0, 100.0),
    sets={"Kering": mu_kering, "Lembab": mu_lembab, "Basah": mu_basah},
)

TEMPERATURE = FuzzyVariable(
    key="suhu",
    label="Suhu Udara",
    unit="°C",
    symbol="y",
    domain=(15.0, 45.0),
    sets={"Sejuk": mu_sejuk, "Normal": mu_normal, "Panas": mu_panas},
)

VARIABLES: tuple[FuzzyVariable, FuzzyVariable] = (MOISTURE, TEMPERATURE)


# ---------------------------------------------------------------------------
# Basis aturan
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Rule:
    """Aturan Sugeno orde-0: JIKA kelembaban DAN suhu MAKA z = konstanta."""

    rule_id: str
    moisture: str
    temperature: str
    output: str

    @property
    def z(self) -> float:
        """Nilai konstanta konsekuen (menit)."""
        return OUTPUT_CONSTANTS[self.output]

    @property
    def condition(self) -> str:
        """Teks kondisi anteseden aturan."""
        return f"{self.moisture} ∧ {self.temperature}"


RULES: tuple[Rule, ...] = (
    Rule("R1", "Kering", "Sejuk", "Sedang"),
    Rule("R2", "Kering", "Normal", "Lama"),
    Rule("R3", "Kering", "Panas", "Lama"),
    Rule("R4", "Lembab", "Sejuk", "Singkat"),
    Rule("R5", "Lembab", "Normal", "Sedang"),
    Rule("R6", "Lembab", "Panas", "Sedang"),
    Rule("R7", "Basah", "Sejuk", "Singkat"),
    Rule("R8", "Basah", "Normal", "Singkat"),
    Rule("R9", "Basah", "Panas", "Sedang"),
)

RECOMMENDATIONS: dict[str, str] = {
    "Singkat": (
        "Tanah masih cukup lembap. Siram sebentar saja agar akar cabai "
        "tidak tergenang dan membusuk."
    ),
    "Sedang": (
        "Kondisi cukup seimbang. Siram secukupnya sampai tanah di sekitar "
        "akar cabai lembap merata."
    ),
    "Lama": (
        "Tanah kering atau udara panas. Siram lebih lama, sebaiknya pagi "
        "atau sore hari, agar tanaman cabai tidak layu."
    ),
}


# ---------------------------------------------------------------------------
# Struktur hasil
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RuleActivation:
    """Hasil evaluasi satu aturan: alpha = MIN(mu kelembaban, mu suhu)."""

    rule: Rule
    mu_moisture: float
    mu_temperature: float
    alpha: float

    @property
    def alpha_z(self) -> float:
        """Perkalian alpha_i * z_i."""
        return self.alpha * self.rule.z

    @property
    def fired(self) -> bool:
        """True bila aturan aktif (alpha > ALPHA_EPS)."""
        return self.alpha > ALPHA_EPS


@dataclass(frozen=True)
class InferenceResult:
    """Ringkasan lengkap satu proses inferensi Sugeno."""

    moisture: float
    temperature: float
    memberships: dict[str, float]
    activations: tuple[RuleActivation, ...]
    fired: tuple[RuleActivation, ...]
    sum_alpha: float
    sum_alpha_z: float
    z_star: float
    category: str
    recommendation: str


# ---------------------------------------------------------------------------
# Proses inferensi
# ---------------------------------------------------------------------------
def _check_value(value: float, variable: FuzzyVariable) -> float:
    """Pastikan nilai berupa angka berhingga di dalam domain variabel."""
    low, high = variable.domain
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise InputDomainError(
            f"{variable.label} harus berupa angka (contoh: {fmt_num(low + 10)})."
        ) from None
    if not math.isfinite(number):
        raise InputDomainError(f"{variable.label} harus berupa angka yang valid.")
    if not low <= number <= high:
        raise InputDomainError(
            f"{variable.label} harus berada pada rentang {fmt_num(low)}–{fmt_num(high)} "
            f"{variable.unit}. Nilai yang dimasukkan: {fmt_num(number)} {variable.unit}."
        )
    return number


def validate_inputs(x: float, y: float) -> tuple[float, float]:
    """Validasi kelembaban x dan suhu y; lempar InputDomainError bila tidak sah."""
    return _check_value(x, MOISTURE), _check_value(y, TEMPERATURE)


def fuzzify(x: float, y: float) -> dict[str, float]:
    """Hitung derajat keanggotaan keenam himpunan untuk input (x, y)."""
    x, y = validate_inputs(x, y)
    degrees = {name: fn(x) for name, fn in MOISTURE.sets.items()}
    degrees.update({name: fn(y) for name, fn in TEMPERATURE.sets.items()})
    return degrees


def categorize(z_star: float) -> str:
    """Kategori durasi: Singkat (< 10), Sedang (10–20), Lama (> 20)."""
    z = round(z_star, 9)  # redam derau floating point di sekitar batas
    if z < 10:
        return "Singkat"
    if z <= 20:
        return "Sedang"
    return "Lama"


def infer(x: float, y: float) -> InferenceResult:
    """Jalankan inferensi Sugeno orde-0 lengkap untuk kelembaban x dan suhu y."""
    x, y = validate_inputs(x, y)
    memberships = fuzzify(x, y)

    activations = tuple(
        RuleActivation(
            rule=rule,
            mu_moisture=memberships[rule.moisture],
            mu_temperature=memberships[rule.temperature],
            alpha=min(memberships[rule.moisture], memberships[rule.temperature]),
        )
        for rule in RULES
    )
    fired = tuple(act for act in activations if act.fired)
    sum_alpha = sum(act.alpha for act in fired)
    sum_alpha_z = sum(act.alpha_z for act in fired)

    if sum_alpha <= ALPHA_EPS:
        raise InferenceError(
            "Tidak ada aturan yang aktif untuk kombinasi input ini, sehingga "
            "durasi penyiraman tidak dapat dihitung. Coba nilai lain."
        )

    z_star = sum_alpha_z / sum_alpha
    category = categorize(z_star)
    return InferenceResult(
        moisture=x,
        temperature=y,
        memberships=memberships,
        activations=activations,
        fired=fired,
        sum_alpha=sum_alpha,
        sum_alpha_z=sum_alpha_z,
        z_star=z_star,
        category=category,
        recommendation=RECOMMENDATIONS[category],
    )


def alpha_per_output(result: InferenceResult) -> dict[str, float]:
    """Jumlah alpha aturan aktif untuk tiap konstanta output (Singkat/Sedang/Lama)."""
    totals = {label: 0.0 for label in OUTPUT_CONSTANTS}
    for act in result.fired:
        totals[act.rule.output] += act.alpha
    return totals


# ---------------------------------------------------------------------------
# Penjelasan rumus (dipakai di UI dan laporan)
# ---------------------------------------------------------------------------
def fmt_num(value: float, decimals: int = 4) -> str:
    """Format angka ringkas: 35 -> '35', 0.25 -> '0.25', 1/3 -> '0.3333'."""
    text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _variable_of(set_name: str) -> FuzzyVariable:
    """Cari variabel pemilik sebuah himpunan."""
    for variable in VARIABLES:
        if set_name in variable.sets:
            return variable
    raise KeyError(f"Himpunan '{set_name}' tidak dikenal.")


def membership_equation(set_name: str) -> list[tuple[str, str]]:
    """Daftar potongan persamaan (ekspresi, syarat) sebuah himpunan."""
    shape = SET_SHAPES[set_name]
    s = _variable_of(set_name).symbol
    p = [fmt_num(v) for v in shape.points]
    if shape.kind == "bahu_kiri":
        a, b = p
        width = fmt_num(shape.points[1] - shape.points[0])
        return [("1", f"{s} ≤ {a}"), (f"({b} − {s}) / {width}", f"{a} < {s} < {b}"),
                ("0", f"{s} ≥ {b}")]
    if shape.kind == "bahu_kanan":
        a, b = p
        width = fmt_num(shape.points[1] - shape.points[0])
        return [("0", f"{s} ≤ {a}"), (f"({s} − {a}) / {width}", f"{a} < {s} < {b}"),
                ("1", f"{s} ≥ {b}")]
    a, b, c = p
    left = fmt_num(shape.points[1] - shape.points[0])
    right = fmt_num(shape.points[2] - shape.points[1])
    return [("0", f"{s} ≤ {a} atau {s} ≥ {c}"), (f"({s} − {a}) / {left}", f"{a} < {s} ≤ {b}"),
            (f"({c} − {s}) / {right}", f"{b} < {s} < {c}")]


def explain_membership(set_name: str, value: float) -> str:
    """Tuliskan potongan rumus yang dipakai beserta angkanya, mis. '(45 − 35) / 20 = 0.5'."""
    shape = SET_SHAPES[set_name]
    variable = _variable_of(set_name)
    mu = variable.sets[set_name](value)
    v = fmt_num(value)
    pts = shape.points

    if shape.kind == "bahu_kiri":
        a, b = pts
        if value <= a:
            return f"1 (karena {v} ≤ {fmt_num(a)})"
        if value < b:
            return f"({fmt_num(b)} − {v}) / {fmt_num(b - a)} = {fmt_num(mu)}"
        return f"0 (karena {v} ≥ {fmt_num(b)})"
    if shape.kind == "bahu_kanan":
        a, b = pts
        if value <= a:
            return f"0 (karena {v} ≤ {fmt_num(a)})"
        if value < b:
            return f"({v} − {fmt_num(a)}) / {fmt_num(b - a)} = {fmt_num(mu)}"
        return f"1 (karena {v} ≥ {fmt_num(b)})"
    a, b, c = pts
    if value <= a or value >= c:
        return f"0 (karena {v} di luar ({fmt_num(a)}, {fmt_num(c)}))"
    if value <= b:
        return f"({v} − {fmt_num(a)}) / {fmt_num(b - a)} = {fmt_num(mu)}"
    return f"({fmt_num(c)} − {v}) / {fmt_num(c - b)} = {fmt_num(mu)}"


# ---------------------------------------------------------------------------
# Data uji dan validasi terhadap perhitungan manual
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ValidationScenario:
    """Satu skenario data uji."""

    no: int
    name: str
    moisture: float
    temperature: float


@dataclass(frozen=True)
class ManualCase:
    """Kasus yang dihitung manual (lembar perhitungan, dibulatkan 2 desimal)."""

    label: str
    moisture: float
    temperature: float
    manual_z: float
    scenario_no: int


VALIDATION_SCENARIOS: tuple[ValidationScenario, ...] = (
    ValidationScenario(1, "Ekstrem Bawah (Sangat Kering & Panas)", 15, 38),
    ValidationScenario(2, "Ekstrem Atas (Sangat Basah & Sejuk)", 85, 20),
    ValidationScenario(3, "Normal (Lembab & Normal)", 50, 29),
    ValidationScenario(4, "Transisi 1 (Kasus Manual 1)", 35, 32),
    ValidationScenario(5, "Transisi 2 (Kasus Manual 2)", 60, 26),
    ValidationScenario(6, "Kering & Sejuk", 20, 21),
    ValidationScenario(7, "Kering & Normal", 25, 29),
    ValidationScenario(8, "Lembab & Panas", 50, 36),
    ValidationScenario(9, "Basah & Panas", 80, 37),
    ValidationScenario(10, "Transisi 3 (Batas Kering-Lembab & Sejuk-Normal)", 40, 25),
)

MANUAL_CASES: tuple[ManualCase, ...] = (
    ManualCase("Kasus Manual 1", 35, 32, 20.71, 4),
    ManualCase("Kasus Manual 2", 60, 26, 8.81, 5),
)


@dataclass(frozen=True)
class ManualComparison:
    """Perbandingan hasil program terhadap perhitungan manual."""

    case: ManualCase
    program_z: float
    error_pct: float

    @property
    def is_valid(self) -> bool:
        """VALID bila galat relatif < VALID_ERROR_LIMIT persen."""
        return self.error_pct < VALID_ERROR_LIMIT


def relative_error_pct(program: float, manual: float) -> float:
    """Galat relatif (%) = |program - manual| / manual * 100."""
    return abs(program - manual) / abs(manual) * 100


def run_validation() -> list[tuple[ValidationScenario, InferenceResult]]:
    """Jalankan inferensi untuk seluruh 10 skenario data uji."""
    return [(sc, infer(sc.moisture, sc.temperature)) for sc in VALIDATION_SCENARIOS]


def compare_manual() -> list[ManualComparison]:
    """Bandingkan hasil program dengan nilai lembar perhitungan manual."""
    comparisons = []
    for case in MANUAL_CASES:
        program_z = infer(case.moisture, case.temperature).z_star
        comparisons.append(
            ManualComparison(case, program_z, relative_error_pct(program_z, case.manual_z))
        )
    return comparisons
