"""Web (Flask) - versi prosedural. Jalankan: python app.py"""

from flask import Flask, jsonify, render_template, request

import fungsi_minimarket as fm

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/produk", methods=["GET"])
def get_produk():
    return jsonify(fm.ambil_semua_produk())


@app.route("/api/riwayat", methods=["GET"])
def get_riwayat():
    """Mengambil seluruh riwayat transaksi, termasuk yang dibatalkan."""
    return jsonify(fm.ambil_riwayat())


@app.route("/api/checkout", methods=["POST"])
def checkout():
    data = request.json or {}
    items = []
    for item in data.get("keranjang", []):
        items.append({"kode": item.get("id_produk"), "qty": item.get("jumlah", 1)})

    hasil = fm.proses_transaksi(
        data.get("nama_pembeli", "Pelanggan"), items, data.get("voucher")
    )
    return jsonify(hasil)


@app.route("/api/batalkan_transaksi", methods=["POST"])
def batalkan_transaksi():
    data = request.get_json(silent=True) or {}
    hasil = fm.batalkan_transaksi(data.get("struk", {}))
    kode_status = 200 if hasil.get("status") == "sukses" else 400
    return jsonify(hasil), kode_status


@app.route("/api/tambah_produk", methods=["POST"])
def tambah_produk():
    data = request.json or {}
    hasil = fm.tambah_produk(
        data.get("kategori"),
        data.get("nama"),
        data.get("harga", 0),
        data.get("stok", 0),
        data.get("extra", ""),
    )
    return jsonify(hasil)


@app.route("/api/edit_produk", methods=["POST"])
def edit_produk():
    data = request.get_json(silent=True) or {}
    hasil = fm.editar_produk(data.get("nama_lama", ""), data.get("kategori", ""), data.get("nama", ""), data.get("harga", 0), data.get("stok", 0), data.get("extra", ""))
    return jsonify(hasil), (200 if hasil.get("status") == "sukses" else 400)


@app.route("/api/hapus_produk", methods=["POST"])
def hapus_produk():
    data = request.get_json(silent=True) or {}
    hasil = fm.hapus_produk(data.get("id_produk", ""))
    kode_status = 200 if hasil.get("status") == "sukses" else 400
    return jsonify(hasil), kode_status


if __name__ == "__main__":
    app.run(debug=True)
