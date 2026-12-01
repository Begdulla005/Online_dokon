import json
import os
import threading
import urllib.request
import webbrowser
from flask import Flask, jsonify, request, send_from_directory
import pymysql
import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)

# Telegram bot sozlamalari
BOT_TOKEN = "9139837721:AAEs90iS2yKucQUPLrK9ojcEKkjUYanrGZA"
CHAT_ID = "5579963983"


def notify_telegram(order, order_id=None):
    if not BOT_TOKEN or "SIZNING_" in BOT_TOKEN or not CHAT_ID or "SIZNING_" in CHAT_ID:
        print("OGOHLANTIRISH: BOT_TOKEN yoki CHAT_ID hali kiritilmagan.")
        return False

    items_lines = "\n".join(
        f"{idx + 1}. {item.get('name', 'Mahsulot')} — {item.get('qty', 1)} dona"
        for idx, item in enumerate(order.get("items", []))
    )

    order_code = f"#{order_id}" if order_id else "Yangi"
    message = (
        f"🛒 <b>Yangi buyurtma ({order_code})</b>\n"
        f"👤 Mijoz: {order.get('customer_name', '')}\n"
        f"📞 Tel: {order.get('phone', '')}\n"
        f"📍 Manzil: {order.get('address', '')}\n\n"
        f"📦 Mahsulotlar:\n{items_lines}\n\n"
        f"💰 Jami: <b>{order.get('total_price', 0)} so'm</b>"
    )

    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }

    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception as exc:
        print("Telegram xabar yuborishda xato:", exc)
        return False


@app.route("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/admin")
def admin_page():
    admin_path = os.path.join(BASE_DIR, "admin.html")
    if os.path.exists(admin_path):
        return send_from_directory(BASE_DIR, "admin.html")
    return "Admin sahifa topilmadi", 404


@app.route("/<path:filename>")
def static_files(filename):
    file_path = os.path.join(BASE_DIR, filename)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return send_from_directory(BASE_DIR, filename)
    return jsonify({"error": "Fayl topilmadi"}), 404


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    contact = str(data.get("contact") or "").strip()
    password = data.get("password") or ""

    if len(name) < 2:
        return jsonify({"ok": False, "error": "Ism va familiyani kiriting."}), 400
    if len(contact) < 5:
        return jsonify({"ok": False, "error": "Telefon yoki emailni to'g'ri kiriting."}), 400
    if len(password) < 6:
        return jsonify({"ok": False, "error": "Parol kamida 6 ta belgidan iborat bo'lsin."}), 400

    try:
        user, err = db.register_user(name=name, contact=contact, password=password, role="user")
        if err:
            return jsonify({"ok": False, "error": err}), 409
        return jsonify({"ok": True, "user": user}), 201
    except Exception as exc:
        print("Ro'yxatdan o'tishda xato:", exc)
        return jsonify({"ok": False, "error": "Bazaga saqlashda xatolik yuz berdi."}), 500


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    contact = str(data.get("contact") or "").strip()
    password = data.get("password") or ""

    if not contact or not password:
        return jsonify({"ok": False, "error": "Kontakt va parolni kiriting."}), 400

    try:
        user = db.authenticate_user(contact=contact, password=password)
        if not user:
            return jsonify({"ok": False, "error": "Telefon/email yoki parol noto'g'ri."}), 401
        return jsonify({"ok": True, "user": user}), 200
    except Exception as exc:
        print("Kirishda xato:", exc)
        return jsonify({"ok": False, "error": "Tizimga kirishda xatolik yuz berdi."}), 500


@app.route("/api/products", methods=["GET"])
def get_products():
    try:
        if hasattr(db, "get_products"):
            return jsonify(db.get_products())
    except Exception as exc:
        print("Mahsulotlarni olishda xato:", exc)
    return jsonify([])


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}

    customer_name = str(data.get("customer_name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    address = str(data.get("address", "")).strip()
    total_price = data.get("total_price", 0)
    items = data.get("items") or []

    if not customer_name or not phone or not address or not items:
        return jsonify({"error": "Ma'lumotlar to'liq emas"}), 400

    order_payload = {
        "customer_name": customer_name,
        "phone": phone,
        "address": address,
        "total_price": total_price,
        "items": items
    }

    order_id = None
    try:
        if hasattr(db, "create_order"):
            order_id = db.create_order(customer_name, phone, address, total_price, items)
    except Exception as exc:
        print("Buyurtmani bazaga saqlashda xato:", exc)

    notify_telegram(order_payload, order_id=order_id)

    return jsonify({
        "ok": True,
        "message": "Buyurtma qabul qilindi",
        "order_id": order_id
    }), 201


if __name__ == "__main__":
    try:
        db.init_db()
        print("Open Server MySQL bazasi (online_dokon) tayyor.")
    except pymysql.MySQLError as exc:
        print("OGOHLANTIRISH: Open Server MySQL ga ulanib bo'lmadi:", exc)
        print("Open Serverni ishga tushiring (MySQL-5.5, port 3306).")

    threading.Timer(1, lambda: webbrowser.open("http://localhost:8000")).start()
    app.run(host="0.0.0.0", port=8000)