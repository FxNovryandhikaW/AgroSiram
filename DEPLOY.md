# 🚀 Panduan Deploy ke Streamlit Community Cloud

Dokumen ini menjelaskan langkah demi langkah untuk memublikasikan aplikasi **AgroSiram** ke **Streamlit Community Cloud** secara gratis.

---

## 1. Persiapan Repositori GitHub
Pastikan isi folder `AgroSiram_Kelompok2_B` berada **di akar (*root*) repositori GitHub** sehingga `app.py`, `requirements.txt`, dan `.streamlit/config.toml` langsung terlihat di tingkat teratas repositori:

```bash
cd AgroSiram_Kelompok2_B
git init
git branch -M main
git add .
git commit -m "Initial release AgroSiram Kelompok 2 Kelas B"
git remote add origin https://github.com/<username>/<nama-repo>.git
git push -u origin main
```

> **Catatan `.gitignore`:** Berkas `.gitignore` sudah dikonfigurasi agar mengabaikan `.venv/`, `__pycache__/`, `.pytest_cache/`, dan `*.zip`, tetapi **tetap menyertakan** folder `assets/`, `docs/`, `.streamlit/config.toml`, dan `requirements.txt`. Jangan pernah menyimpan `.streamlit/secrets.toml` ke repositori publik.

---

## 2. Langkah Deploy di `share.streamlit.io`
1. Buka [https://share.streamlit.io](https://share.streamlit.io) dan masuk menggunakan akun GitHub Anda.
2. Klik tombol **Create app** (atau **New app**) di pojok kanan atas, lalu pilih **Yup, I have an app**.
3. Isi formulir konfigurasi:
   - **Repository:** `<username>/<nama-repo>`
   - **Branch:** `main`
   - **Main file path:** `app.py` (jika repo Anda menaruh proyek di dalam subfolder `AgroSiram_Kelompok2_B/`, isi dengan `AgroSiram_Kelompok2_B/app.py`).
   - **App URL (opsional):** misalnya `agrosiram-kelompok2b`.
4. Klik **Advanced settings...**:
   - Pada **Python version**, pilih **3.11** (selaras dengan lingkungan pengujian proyek).
   - Klik **Save**.
5. Klik **Deploy!** dan tunggu sekitar 1–2 menit hingga instalasi `requirements.txt` selesai dan aplikasi terbuka otomatis.

---

## 3. Dependensi Hosting (`requirements.txt`)
Streamlit Community Cloud otomatis membaca `requirements.txt`. Berkas ini sengaja dijaga ringan dan hanya memuat empat paket inti dengan versi ter-pin:
```text
streamlit==1.68.0
plotly==7.2.0
pandas==3.1.2
numpy==2.4.6
```
Paket pembuat laporan dan pengujian (`reportlab`, `python-pptx`, `matplotlib`, `pytest`) ditempatkan terpisah di `requirements-docs.txt` sehingga tidak membebani server produksi.

---

## 4. Cara Memperbarui Aplikasi (Update)
Setiap perubahan kode yang di-*push* ke branch `main` akan otomatis memicu pembaruan aplikasi di Streamlit Community Cloud:
```bash
git add .
git commit -m "Perbarui tampilan atau aturan"
git push origin main
```
Bila perubahan menyangkut `requirements.txt`, buka menu **Manage app** (pojok kanan bawah layar aplikasi) → klik ikon titik tiga `⋮` → pilih **Reboot app**.

---

## 5. Pemecahan Masalah (*Troubleshooting*)

| Gejala / Pesan Galat | Penyebab Umum | Solusi |
|---|---|---|
| **Installer returned a non-zero exit code** saat memasang paket | Versi Python di Cloud tidak cocok dengan roda biner (*wheel*) paket ter-pin | Buka **Manage app → Settings → General**, pastikan **Python version = 3.11**, lalu pilih **Reboot app** (atau longgarkan pin minor menjadi `>=` bila memakai Python lebih baru). |
| **`FileNotFoundError: ... styles.css`** | Aplikasi dijalankan dari direktori kerja berbeda atau `styles.css` belum ter-*commit* | `app.py` sudah memuat aset relatif lewat `Path(__file__).parent / "styles.css"`. Pastikan `styles.css` ikut ter-*push* ke GitHub (`git status`) dan perhatikan huruf besar/kecil nama berkas karena server Cloud berbasis Linux (*case-sensitive*). |
| **Tema warna kembali ke bawaan putih/abu-abu** | `.streamlit/config.toml` tidak berada di akar repositori tempat `streamlit` dijalankan | Pastikan `.streamlit/config.toml` berada di akar repositori GitHub (sejajar dengan `README.md`), lalu lakukan **Reboot app**. |
| **Data tidak berubah setelah pembaruan skenario** | Cache `@st.cache_data` masih menyimpan tabel sebelumnya | Klik menu `⋮` di kanan atas aplikasi atau **Manage app → Clear cache**, lalu muat ulang halaman. |
