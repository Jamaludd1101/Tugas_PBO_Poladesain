from __future__ import annotations

import csv
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

BENCHMARK_DIR = Path(__file__).resolve().parent
ROOT_DIR = BENCHMARK_DIR.parent
DATASET_FILE = BENCHMARK_DIR / "dataset_awal.json"
JUMLAH_PENGULANGAN = 5

VERSIONS = {
    "Prosedural": {
        "folder": ROOT_DIR / "tanpa_oop",
        "module": "fungsi_minimarket",
        "function": "simulasi_batch_checkout",
    },
    "OOP": {
        "folder": ROOT_DIR / "Implementasi-UML",
        "module": "toko",
        "function": "simulasi_batch_checkout",
    },
    "Design Pattern": {
        "folder": ROOT_DIR / "poladesain",
        "module": "minimarket_facade",
        "function": "simulasi_batch_checkout",
    },
}

WORKER_CODE = r'''
import importlib
import json
import time
import tracemalloc

module = importlib.import_module(MODULE_NAME)
fungsi = getattr(module, FUNCTION_NAME)

with open(DATASET_FILE, "r", encoding="utf-8") as file:
    dataset = json.load(file)

tracemalloc.start()
mulai = time.perf_counter()
hasil = fungsi(dataset["daftar_order"])
durasi = time.perf_counter() - mulai
_, memori_puncak = tracemalloc.get_traced_memory()
tracemalloc.stop()

jumlah_sukses = sum(1 for item in hasil if item.get("status") == "sukses")
jumlah_gagal = len(hasil) - jumlah_sukses

print("__BENCH_RESULT__" + json.dumps({
    "waktu_detik": durasi,
    "memori_puncak_kb": memori_puncak / 1024,
    "jumlah_order": len(hasil),
    "jumlah_sukses": jumlah_sukses,
    "jumlah_gagal": jumlah_gagal
}))
'''


def baca_dataset():
    with DATASET_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def reset_data(folder: Path, produk_awal: list[dict]) -> None:
    with (folder / "database_toko.json").open("w", encoding="utf-8") as file:
        json.dump(produk_awal, file, ensure_ascii=False, indent=4)
    with (folder / "riwayat.json").open("w", encoding="utf-8") as file:
        json.dump([], file, ensure_ascii=False, indent=4)


def jalankan_satu_tes(nama_versi: str, konfigurasi: dict, dataset: dict) -> dict:
    folder = konfigurasi["folder"]
    reset_data(folder, dataset["produk_awal"])

    kode_worker = (
        "MODULE_NAME = " + repr(konfigurasi["module"]) + "\n"
        "FUNCTION_NAME = " + repr(konfigurasi["function"]) + "\n"
        "DATASET_FILE = " + repr(str(DATASET_FILE)) + "\n"
        + WORKER_CODE
    )
    proses = subprocess.run(
        [sys.executable, "-c", kode_worker],
        cwd=str(folder), capture_output=True, text=True, encoding="utf-8"
    )
    if proses.returncode != 0:
        raise RuntimeError(
            f"Pengujian {nama_versi} gagal.\n{proses.stderr}\n{proses.stdout}"
        )

    baris = [
        x for x in proses.stdout.splitlines()
        if x.startswith("__BENCH_RESULT__")
    ]
    if not baris:
        raise RuntimeError(f"Hasil {nama_versi} tidak ditemukan: {proses.stdout}")
    return json.loads(baris[-1].replace("__BENCH_RESULT__", "", 1))


def hitung_metrik_kode(folder: Path) -> dict:
    file_python = [
        p for p in folder.rglob("*.py") if "__pycache__" not in p.parts
    ]
    total_loc = 0
    total_percabangan = 0
    daftar_cc = []

    try:
        from radon.complexity import cc_visit
        from radon.raw import analyze
    except ImportError:
        raise RuntimeError("Modul radon belum terpasang. Jalankan: pip install radon")

    for path in file_python:
        source = path.read_text(encoding="utf-8")
        total_loc += analyze(source).loc
        total_percabangan += len(
            re.findall(r"^\s*(?:if|elif|else)\b", source, flags=re.MULTILINE)
        )
        daftar_cc.extend(block.complexity for block in cc_visit(source))

    return {
        "jumlah_file_python": len(file_python),
        "loc": total_loc,
        "jumlah_percabangan": total_percabangan,
        "rata_rata_cc": statistics.mean(daftar_cc) if daftar_cc else 0,
        "cc_maksimum": max(daftar_cc, default=0),
    }


def persen_perbaikan(awal: float, baru: float) -> float:
    return 0.0 if awal == 0 else ((awal - baru) / awal) * 100


def main():
    dataset = baca_dataset()
    hasil_akhir = []

    print("=== BENCHMARK LOKAMART ===")
    print(f"Jumlah produk: {len(dataset['produk_awal'])}")
    print(f"Jumlah order: {len(dataset['daftar_order'])}")
    print(f"Pengulangan: {JUMLAH_PENGULANGAN} kali\n")

    for nama, konfigurasi in VERSIONS.items():
        print(f"Menguji versi {nama} ...")
        pengulangan = []
        for nomor in range(JUMLAH_PENGULANGAN):
            hasil = jalankan_satu_tes(nama, konfigurasi, dataset)
            pengulangan.append(hasil)
            print(
                f"  Tes {nomor + 1}: {hasil['waktu_detik']:.6f} detik, "
                f"{hasil['memori_puncak_kb']:.2f} KB, "
                f"{hasil['jumlah_sukses']} order sukses"
            )

        metrik = hitung_metrik_kode(konfigurasi["folder"])
        hasil_akhir.append({
            "versi": nama,
            "waktu_rata_rata_detik": statistics.mean(
                x["waktu_detik"] for x in pengulangan
            ),
            "memori_puncak_rata_rata_kb": statistics.mean(
                x["memori_puncak_kb"] for x in pengulangan
            ),
            "jumlah_order": len(dataset["daftar_order"]),
            "order_sukses": pengulangan[-1]["jumlah_sukses"],
            "order_gagal": pengulangan[-1]["jumlah_gagal"],
            **metrik,
        })
        print()

    baseline = hasil_akhir[0]
    for row in hasil_akhir:
        row["perbaikan_waktu_vs_prosedural_persen"] = persen_perbaikan(
            baseline["waktu_rata_rata_detik"], row["waktu_rata_rata_detik"]
        )
        row["perbaikan_memori_vs_prosedural_persen"] = persen_perbaikan(
            baseline["memori_puncak_rata_rata_kb"],
            row["memori_puncak_rata_rata_kb"]
        )
        row["perbaikan_cc_vs_prosedural_persen"] = persen_perbaikan(
            baseline["rata_rata_cc"], row["rata_rata_cc"]
        )

    csv_path = BENCHMARK_DIR / "hasil_benchmark.csv"
    columns = list(hasil_akhir[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(hasil_akhir)

    md_path = BENCHMARK_DIR / "hasil_benchmark.md"
    with md_path.open("w", encoding="utf-8") as file:
        file.write("# Hasil Benchmark LokaMart\n\n")
        file.write(
            f"Dataset: {len(dataset['produk_awal'])} produk dan "
            f"{len(dataset['daftar_order'])} order. "
            f"Setiap versi diuji {JUMLAH_PENGULANGAN} kali.\n\n"
        )
        file.write(
            "| Versi | Waktu rata-rata (detik) | Memori puncak rata-rata (KB) "
            "| Order sukses | LOC | Percabangan | Rata-rata CC | CC maksimum |\n"
        )
        file.write("|---|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in hasil_akhir:
            file.write(
                f"| {r['versi']} | {r['waktu_rata_rata_detik']:.6f} "
                f"| {r['memori_puncak_rata_rata_kb']:.2f} "
                f"| {r['order_sukses']} | {r['loc']} "
                f"| {r['jumlah_percabangan']} | {r['rata_rata_cc']:.2f} "
                f"| {r['cc_maksimum']} |\n"
            )
        file.write("\n## Persentase Perbaikan terhadap Prosedural\n\n")
        file.write("| Versi | Waktu (%) | Memori (%) | Kompleksitas rata-rata (%) |\n")
        file.write("|---|---:|---:|---:|\n")
        for r in hasil_akhir:
            file.write(
                f"| {r['versi']} "
                f"| {r['perbaikan_waktu_vs_prosedural_persen']:.2f} "
                f"| {r['perbaikan_memori_vs_prosedural_persen']:.2f} "
                f"| {r['perbaikan_cc_vs_prosedural_persen']:.2f} |\n"
            )
        file.write(
            "\nCatatan: persentase positif berarti nilai metrik lebih rendah "
            "daripada versi prosedural. LOC dan jumlah percabangan adalah "
            "ukuran kode, bukan otomatis berarti kualitas lebih baik.\n"
        )

    print("=== SELESAI ===")
    print(f"Hasil CSV: {csv_path}")
    print(f"Hasil Markdown: {md_path}")
    print("Pastikan jumlah order sukses ketiga versi sama.")


if __name__ == "__main__":
    main()
