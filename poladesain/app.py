
"""Server Web Flask LokaMart dengan Design Pattern."""

from __future__ import annotations

from flask import Flask, jsonify, render_template, request

if __package__:
    from .minimarket_facade import MinimarketFacade
else:
    from minimarket_facade import MinimarketFacade


app = Flask(__name__)
facade = MinimarketFacade("LokaMart")


@app.route("/")
def index():
    """Menampilkan halaman utama."""
    return render_template("index.html")


@app.route("/api/produk", methods=["GET"])
def get_produk():
    """Mengambil seluruh data produk."""
    return jsonify(facade.ambil_semua_produk())


@app.route("/api/riwayat", methods=["GET"])
def get_riwayat():
    """Mengambil riwayat transaksi."""
    return jsonify(facade.ambil_riwayat())


@app.route("/api/checkout", methods=["POST"])
def checkout():
    """Memproses transaksi checkout."""
    try:
        data = request.get_json(silent=True) or {}

        nama_pembeli = data.get(
            "nama_pembeli", "Pelanggan Web"
        )

        keranjang = data.get("keranjang") or data.get("items") or []

        hasil = facade.proses_checkout(
            nama_pembeli=nama_pembeli,
            items=keranjang,
            kode_voucher=data.get("voucher"),
            saldo_awal=data.get("saldo"),
            simpan_ke_disk=True,
            verbose=False,
        )

        if hasil["status"] == "sukses":
            return jsonify({
                "status": "sukses",
                "pesan": "Transaksi berhasil diproses.",
                "struk": hasil["struk"],
            })

        return jsonify({
            "status": "gagal",
            "pesan": hasil["pesan"],
        }), 400

    except Exception as error:
        print("ERROR CHECKOUT:", error)
        return jsonify({
            "status": "gagal",
            "pesan": "Terjadi kesalahan saat checkout.",
        }), 500


@app.route("/api/batalkan_transaksi", methods=["POST"])
def batalkan_transaksi():
    """Membatalkan transaksi."""
    try:
        data = request.get_json(silent=True) or {}

        hasil = facade.batalkan_transaksi(
            data.get("struk", {})
        )

        status_code = (
            200 if hasil["status"] == "sukses" else 400
        )

        return jsonify(hasil), status_code

    except Exception as error:
        print("ERROR BATAL TRANSAKSI:", error)
        return jsonify({
            "status": "gagal",
            "pesan": "Terjadi kesalahan saat membatalkan transaksi.",
        }), 500


@app.route("/api/tambah_produk", methods=["POST"])
def tambah_produk():
    """Menambahkan produk dan menyimpan ke database JSON."""
    try:
        data = request.get_json(silent=True) or {}

        print("\n========== DEBUG TAMBAH PRODUK ==========")
        print("DATA DITERIMA:", data)

        hasil = facade.tambah_produk(
            kategori=data.get("kategori", ""),
            nama=data.get("nama", ""),
            harga=data.get("harga", 0),
            stok=data.get("stok", 0),
            extra=data.get("extra", ""),
        )

        print("HASIL:", hasil)
        print(
            "JUMLAH PRODUK:",
            len(facade.ambil_semua_produk())
        )
        print(
            "FILE DATABASE:",
            facade.db_manager._path_produk
        )

        print("=========================================\n")

        status_code = (
            200 if hasil["status"] == "sukses" else 400
        )

        return jsonify({
            "status": hasil["status"],
            "pesan": hasil["pesan"],
            "produk": hasil.get("produk"),
        }), status_code

    except Exception as error:
        print("\nERROR TAMBAH PRODUK:", repr(error))

        return jsonify({
            "status": "gagal",
            "pesan": f"Terjadi kesalahan server: {error}",
        }), 500


@app.route("/api/edit_produk", methods=["POST"])
def edit_produk():
    """Mengedit produk."""
    try:
        data = request.get_json(silent=True) or {}

        hasil = facade.edit_produk(
            nama_lama=data.get("nama_lama", ""),
            kategori=data.get("kategori", ""),
            nama=data.get("nama", ""),
            harga=data.get("harga", 0),
            stok=data.get("stok", 0),
            extra=data.get("extra", ""),
        )

        status_code = (
            200 if hasil["status"] == "sukses" else 400
        )

        return jsonify(hasil), status_code

    except Exception as error:
        print("ERROR EDIT PRODUK:", repr(error))
        return jsonify({
            "status": "gagal",
            "pesan": f"Terjadi kesalahan saat mengedit produk: {error}",
        }), 500


@app.route("/api/hapus_produk", methods=["POST"])
def hapus_produk():
    """Menghapus produk."""
    try:
        data = request.get_json(silent=True) or {}

        hasil = facade.hapus_produk(
            data.get("id_produk", "")
        )

        status_code = (
            200 if hasil["status"] == "sukses" else 404
        )

        return jsonify(hasil), status_code

    except Exception as error:
        print("ERROR HAPUS PRODUK:", repr(error))
        return jsonify({
            "status": "gagal",
            "pesan": f"Terjadi kesalahan saat menghapus produk: {error}",
        }), 500


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=True
    )