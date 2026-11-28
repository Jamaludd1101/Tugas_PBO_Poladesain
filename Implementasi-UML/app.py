
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import BadRequest
import json
import os
import uuid

from produk import Mainan, Makanan, Minuman, MakananBeku
from toko import Toko


app = Flask(__name__)

toko = Toko("Minimarket OOP")
toko.muat_database_json("database_toko.json")

FILE_TRANSAKSI = "transaksi_oop.json"


def muat_transaksi():
    if not os.path.exists(FILE_TRANSAKSI):
        return {}

    try:
        with open(FILE_TRANSAKSI, "r", encoding="utf-8") as file:
            data = json.load(file)

        return data if isinstance(data, dict) else {}

    except (json.JSONDecodeError, OSError):
        return {}


def simpan_transaksi(data):
    with open(FILE_TRANSAKSI, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


transaksi_aktif = muat_transaksi()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/produk", methods=["GET"])
def get_produk():
    data_produk = []

    for produk in toko.daftar_produk:
        item = produk.to_dict()
        item["id_produk"] = produk.nama

        if isinstance(produk, MakananBeku):
            item["kategori"] = "Makanan Beku"

        data_produk.append(item)

    return jsonify(data_produk)


@app.route("/api/checkout", methods=["POST"])
def checkout():
    data_transaksi = request.get_json(silent=True) or {}
    keranjang_frontend = data_transaksi.get("keranjang", [])

    if not isinstance(keranjang_frontend, list) or not keranjang_frontend:
        return jsonify({
            "status": "gagal",
            "pesan": "Keranjang masih kosong."
        }), 400

    item_valid = []
    total_diminta = {}

    for item in keranjang_frontend:
        if not isinstance(item, dict):
            return jsonify({
                "status": "gagal",
                "pesan": "Format item keranjang tidak valid."
            }), 400

        nama_produk = str(item.get("id_produk", "")).strip()

        try:
            jumlah_beli = int(item.get("jumlah", 1))
        except (TypeError, ValueError):
            return jsonify({
                "status": "gagal",
                "pesan": "Jumlah produk tidak valid."
            }), 400

        produk = toko.cari_produk(nama_produk)

        if not produk:
            return jsonify({
                "status": "gagal",
                "pesan": f"Produk {nama_produk} tidak ditemukan."
            }), 404

        if jumlah_beli <= 0:
            return jsonify({
                "status": "gagal",
                "pesan": "Jumlah pembelian harus lebih dari 0."
            }), 400

        total_diminta[nama_produk] = (
            total_diminta.get(nama_produk, 0) + jumlah_beli
        )

        item_valid.append((produk, jumlah_beli))

    for nama_produk, jumlah in total_diminta.items():
        produk = toko.cari_produk(nama_produk)

        if not produk.cek_stok(jumlah):
            return jsonify({
                "status": "gagal",
                "pesan": (
                    f"Stok {nama_produk} tidak mencukupi. "
                    f"Stok tersedia: {produk.stok}."
                )
            }), 400

    for produk, jumlah in item_valid:
        produk.kurangi_stok(jumlah)

    toko.simpan_database_json("database_toko.json")

    id_transaksi = str(uuid.uuid4())

    transaksi_aktif[id_transaksi] = {
        "nama_pembeli": data_transaksi.get(
            "nama_pembeli", "Pembeli"
        ),
        "items": [
            {
                "nama": produk.nama,
                "jumlah": jumlah
            }
            for produk, jumlah in item_valid
        ],
        "status": "aktif"
    }

    simpan_transaksi(transaksi_aktif)

    return jsonify({
        "status": "sukses",
        "pesan": "Transaksi berhasil diproses.",
        "id_transaksi": id_transaksi
    }), 200


@app.route("/api/batalkan_transaksi", methods=["POST"])
def batalkan_transaksi():

    # Memastikan request menggunakan JSON
    if not request.is_json:
        return jsonify({
            "status": "gagal",
            "pesan": "Content-Type harus application/json."
        }), 400

    # Memeriksa apakah format JSON valid
    try:
        data = request.get_json()
    except BadRequest:
        return jsonify({
            "status": "gagal",
            "pesan": "Format JSON tidak valid."
        }), 400

    # Memastikan data JSON berbentuk objek
    if not isinstance(data, dict):
        return jsonify({
            "status": "gagal",
            "pesan": "Data JSON harus berupa objek."
        }), 400

    # Memeriksa ID transaksi
    id_transaksi = data.get("id_transaksi")

    if not isinstance(id_transaksi, str) or not id_transaksi.strip():
        return jsonify({
            "status": "gagal",
            "pesan": "ID transaksi wajib diisi."
        }), 400

    id_transaksi = id_transaksi.strip()

    # Memeriksa keberadaan transaksi
    if id_transaksi not in transaksi_aktif:
        return jsonify({
            "status": "gagal",
            "pesan": "Transaksi tidak ditemukan."
        }), 404

    transaksi = transaksi_aktif[id_transaksi]

    # Mencegah pembatalan transaksi dua kali
    if transaksi.get("status") != "aktif":
        return jsonify({
            "status": "gagal",
            "pesan": "Transaksi ini sudah dibatalkan."
        }), 400

    # Memastikan semua produk transaksi masih tersedia
    produk_ditemukan = []

    for item in transaksi["items"]:
        produk = toko.cari_produk(item["nama"])

        if not produk:
            return jsonify({
                "status": "gagal",
                "pesan": (
                    f"Produk {item['nama']} tidak ditemukan. "
                    "Stok tidak diubah."
                )
            }), 409

        try:
            jumlah = int(item["jumlah"])
        except (TypeError, ValueError, KeyError):
            return jsonify({
                "status": "gagal",
                "pesan": "Data jumlah produk dalam transaksi tidak valid."
            }), 409

        if jumlah <= 0:
            return jsonify({
                "status": "gagal",
                "pesan": "Jumlah produk dalam transaksi tidak valid."
            }), 409

        produk_ditemukan.append((produk, jumlah))

    # Mengembalikan stok produk
    for produk, jumlah in produk_ditemukan:
        produk.tambah_stok(jumlah)

    # Menyimpan perubahan stok
    toko.simpan_database_json("database_toko.json")

    # Mengubah status transaksi
    transaksi["status"] = "dibatalkan"
    simpan_transaksi(transaksi_aktif)

    return jsonify({
        "status": "sukses",
        "pesan": "Transaksi berhasil dibatalkan dan stok telah dikembalikan."
    }), 200


@app.route("/api/tambah_produk", methods=["POST"])
def tambah_produk():
    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):
        return jsonify({
            "status": "gagal",
            "pesan": "Format data tidak valid."
        }), 400

    kategori = data.get("kategori")
    nama = data.get("nama")

    try:
        harga = int(data.get("harga", 0))
        stok = int(data.get("stok", 0))
    except (ValueError, TypeError):
        return jsonify({
            "status": "gagal",
            "pesan": "Harga dan stok harus berupa angka."
        }), 400

    if not nama or harga <= 0 or stok < 0:
        return jsonify({
            "status": "gagal",
            "pesan": "Data tidak lengkap atau tidak valid."
        }), 400

    if toko.cari_produk(nama):
        return jsonify({
            "status": "gagal",
            "pesan": "Produk dengan nama tersebut sudah ada."
        }), 400

    extra = data.get("extra", "")

    if kategori == "makanan":
        p = Makanan(nama, harga, stok, extra)

    elif kategori == "makanan beku":
        p = MakananBeku(nama, harga, stok, extra)

    elif kategori == "mainan":
        try:
            p = Mainan(nama, harga, stok, int(extra))
        except (ValueError, TypeError):
            return jsonify({
                "status": "gagal",
                "pesan": "Rekomendasi umur harus berupa angka."
            }), 400

    elif kategori == "minuman":
        try:
            p = Minuman(nama, harga, stok, int(extra))
        except (ValueError, TypeError):
            return jsonify({
                "status": "gagal",
                "pesan": "Ukuran minuman harus berupa angka."
            }), 400

    else:
        return jsonify({
            "status": "gagal",
            "pesan": "Kategori tidak dikenal."
        }), 400

    toko.tambah_produk(p)
    toko.simpan_database_json("database_toko.json")

    return jsonify({
        "status": "sukses",
        "pesan": f"Produk {nama} berhasil ditambahkan!"
    }), 200


@app.route("/api/edit_produk", methods=["POST"])
def edit_produk():
    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):
        return jsonify({
            "status": "gagal",
            "pesan": "Format data tidak valid."
        }), 400

    nama_lama = str(data.get("nama_lama", "")).strip()

    kategori = " ".join(
        str(data.get("kategori", "")).strip().lower().split()
    )

    if kategori == "makananbeku":
        kategori = "makanan beku"

    nama = str(data.get("nama", "")).strip()
    extra = data.get("extra", "")

    try:
        harga = int(data.get("harga", 0))
        stok = int(data.get("stok", 0))
    except (TypeError, ValueError):
        return jsonify({
            "status": "gagal",
            "pesan": "Harga dan stok harus berupa angka bulat."
        }), 400

    if not nama_lama or not nama or harga <= 0 or stok < 0:
        return jsonify({
            "status": "gagal",
            "pesan": "Nama, harga, atau stok tidak valid."
        }), 400

    kelas = {
        "makanan": Makanan,
        "makanan beku": MakananBeku,
        "mainan": Mainan,
        "minuman": Minuman,
    }.get(kategori)

    if kelas is None:
        return jsonify({
            "status": "gagal",
            "pesan": "Kategori tidak dikenal."
        }), 400

    lama = toko.cari_produk(nama_lama)

    if lama is None:
        return jsonify({
            "status": "gagal",
            "pesan": "Produk tidak ditemukan."
        }), 404

    if any(
        x.nama.lower() == nama.lower() and x is not lama
        for x in toko.daftar_produk
    ):
        return jsonify({
            "status": "gagal",
            "pesan": "Nama produk sudah digunakan."
        }), 400

    try:
        if kategori == "minuman":
            extra = int(extra)

            if extra <= 0:
                raise ValueError

        elif kategori == "mainan":
            extra = int(extra)

            if extra < 0:
                raise ValueError

        else:
            extra = str(extra).strip()

            if not extra:
                raise ValueError

        baru = kelas(nama, harga, stok, extra)

    except (TypeError, ValueError):
        pesan = (
            "Ukuran minuman harus angka lebih dari 0 ml."
            if kategori == "minuman"
            else (
                "Rekomendasi umur harus angka minimal 0."
                if kategori == "mainan"
                else "Tanggal kedaluwarsa tidak boleh kosong."
            )
        )

        return jsonify({
            "status": "gagal",
            "pesan": pesan
        }), 400

    posisi = toko.daftar_produk.index(lama)
    toko.daftar_produk[posisi] = baru

    toko.simpan_database_json("database_toko.json")

    return jsonify({
        "status": "sukses",
        "pesan": f"Produk {nama} berhasil diperbarui."
    }), 200


@app.route("/api/hapus_produk", methods=["POST"])
def hapus_produk():
    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):
        return jsonify({
            "status": "gagal",
            "pesan": "Format data tidak valid."
        }), 400

    nama = data.get("id_produk", "")

    if not isinstance(nama, str):
        return jsonify({
            "status": "gagal",
            "pesan": "Nama produk tidak valid."
        }), 400

    nama = nama.strip()

    if not nama:
        return jsonify({
            "status": "gagal",
            "pesan": "Nama produk tidak ditemukan."
        }), 400

    produk = toko.cari_produk(nama)

    if not produk:
        return jsonify({
            "status": "gagal",
            "pesan": "Produk tidak ditemukan."
        }), 404

    toko.daftar_produk.remove(produk)
    toko.simpan_database_json("database_toko.json")

    return jsonify({
        "status": "sukses",
        "pesan": f"Produk {nama} berhasil dihapus."
    }), 200


if __name__ == "__main__":
    app.run(debug=True, port=5001, use_reloader=False)
