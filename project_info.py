"""Identitas proyek AgroSiram (satu sumber untuk UI, laporan, dan salindia)."""

from __future__ import annotations

from dataclasses import dataclass

APP_NAME = "AgroSiram"
TITLE = (
    "AgroSiram: Sistem Pakar Penentuan Durasi Penyiraman Tanaman Cabai "
    "Berbasis Web Menggunakan Metode Fuzzy Sugeno"
)
TAGLINE = (
    "Rekomendasi durasi penyiraman cabai yang cerdas dari kelembaban tanah "
    "dan suhu udara."
)
COURSE = "Sistem Pakar"
COURSE_CODE = "COM620305"
SEMESTER = "Semester 5"
FACULTY = "Fakultas Matematika dan Ilmu Pengetahuan Alam"
UNIVERSITY = "Universitas Lampung"
GROUP = "Kelompok 2 Kelas B"
YEAR = "2026"
LECTURERS: tuple[str, ...] = (
    "Riska Amalia Praptiwi, S.Kom., M.Cs.",
    "Sandi Badiwibowo Atim, M.Kom.",
)


@dataclass(frozen=True)
class Member:
    """Anggota kelompok beserta perannya."""

    name: str
    npm: str
    role: str


MEMBERS: tuple[Member, ...] = (
    Member("Fx Novryandhika Widyanto", "2457051013",
           "Arsitektur Web & Mesin Inferensi Fuzzy Sugeno"),
    Member("Muhammad Arif", "2417051045",
           "Antarmuka Streamlit, Tabel Fired Rules & Visualisasi Kurva"),
    Member("Rahmad Veri Apriansah", "2417051036",
           "Pemodelan Matematis, Validasi 2 Perhitungan Manual & 10 Data Uji"),
    Member("Filut Ridho Aji", "2417051061",
           "Laporan Teknis PDF, Salindia Presentasi & Pengemasan Arsip ZIP"),
)
