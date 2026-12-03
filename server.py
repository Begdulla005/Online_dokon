import html
import json
import os
import secrets
import threading
import urllib.error
import urllib.request
import webbrowser
from urllib.parse import urlparse
from flask import Flask, jsonify, request, send_from_directory, session
import pymysql
import config
import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.secret_key = config.FLASK_SECRET_KEY or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

BOT_TOKEN = str(getattr(config, "BOT_TOKEN", "") or "").strip()
CHAT_ID = str(getattr(config, "CHAT_ID", "") or "").strip()


def notify_telegram(order, order_id=None):
    if not BOT_TOKEN or not CHAT_ID or "SIZNING_" in BOT_TOKEN or "SIZNING_" in CHAT_ID:
        msg = "BOT_TOKEN yoki CHAT_ID sozlanmagan."
        print("OGOHLANTIRISH:", msg)
        return False, msg

    items_lines = "\n".join(
        f"{idx + 1}. {html.escape(str(item.get('name', 'Mahsulot')))} — {item.get('qty', 1)} dona"
        for idx, item in enumerate(order.get("items", []))
    )

    order_code = f"#{order_id}" if order_id else "Yangi"
    formatted_total = f"{int(order.get('total_price', 0)):,}".replace(",", " ")
    message = (
        f"🛒 <b>Yangi buyurtma ({order_code})</b>\n"
        f"👤 Mijoz: {html.escape(str(order.get('customer_name', '')))}\n"
        f"📞 Tel: {html.escape(str(order.get('phone', '')))}\n"
        f"📍 Manzil: {html.escape(str(order.get('address', '')))}\n\n"
        f"📦 Mahsulotlar:\n{items_lines}\n\n"
        f"💰 Jami: <b>{formatted_total} so'm</b>"
    )

    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }

    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            if resp.status == 200 and body.get("ok"):
                return True, None
            err = body.get("description") or str(body)
            print("Telegram API javob xatosi:", err)
            return False, err
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        print("Telegram HTTP xato:", exc.code, detail)
        return False, f"Telegram HTTP {exc.code}: {detail}"
    except Exception as exc:
        print("Telegram xabar yuborishda xato:", exc)
        return False, str(exc)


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


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.get_user_by_id(user_id)


def admin_error():
    try:
        user = current_user()
    except Exception as exc:
        print("Admin huquqini tekshirishda xato:", exc)
        return jsonify({"ok": False, "error": "Server bilan bog'lanib bo'lmadi."}), 503
    if not user:
        return jsonify({"ok": False, "error": "Avval tizimga kiring."}), 401
    if user.get("role") != "admin":
        return jsonify({"ok": False, "error": "Bu amal faqat admin uchun."}), 403
    return None


@app.route("/api/session", methods=["GET"])
def api_session():
    try:
        user = current_user()
        return jsonify({"user": user})
    except Exception as exc:
        print("Sessiyani tekshirishda xato:", exc)
        return jsonify({"ok": False, "error": "Server bilan bog'lanib bo'lmadi."}), 503


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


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
    if len(contact) > 190:
        return jsonify({"ok": False, "error": "Telefon raqami yoki email juda uzun."}), 400
    if len(password) < 6:
        return jsonify({"ok": False, "error": "Parol kamida 6 ta belgidan iborat bo'lsin."}), 400

    try:
        user, err = db.register_user(name=name, contact=contact, password=password, role="user")
        if err:
            return jsonify({"ok": False, "error": err}), 409
        session.clear()
        session["user_id"] = user["id"]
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
        db.record_login(user["id"])
        session.clear()
        session["user_id"] = user["id"]
        return jsonify({"ok": True, "user": user}), 200
    except Exception as exc:
        print("Kirishni tekshirish yoki saqlashda xato:", exc)
        return jsonify({"ok": False, "error": "Tizimga kirishni saqlab bo'lmadi."}), 500


@app.route("/api/products", methods=["GET", "POST"])
def products_collection():
    if request.method == "GET":
        try:
            return jsonify(db.get_products())
        except Exception as exc:
            print("Mahsulotlarni olishda xato:", exc)
            return jsonify({"ok": False, "error": "Mahsulotlarni yuklab bo'lmadi."}), 503

    error = admin_error()
    if error:
        return error

    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    cat = str(data.get("cat") or "").strip()
    image = str(data.get("image") or "").strip()
    try:
        price = int(data.get("price"))
        stock = int(data.get("stock", 10))
        old_price = data.get("old_price")
        old_price = int(old_price) if old_price not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Narx va ombordagi sonni to'g'ri kiriting."}), 400

    if not name or len(name) > 255 or not cat or len(cat) > 120:
        return jsonify({"ok": False, "error": "Mahsulot nomi yoki kategoriyasi noto'g'ri."}), 400
    if price < 0 or stock < 0 or (old_price is not None and old_price < 0):
        return jsonify({"ok": False, "error": "Narx va ombordagi son manfiy bo'lishi mumkin emas."}), 400
    if image and (urlparse(image).scheme not in ("http", "https") or len(image) > 2048):
        return jsonify({"ok": False, "error": "Rasm havolasi http yoki https bilan boshlanishi kerak."}), 400

    product = {
        "name": name,
        "cat": cat,
        "price": price,
        "old_price": old_price,
        "emoji": str(data.get("emoji") or "📦")[:32],
        "image": image,
        "description": str(data.get("description") or "").strip()[:5000],
        "stock": stock,
    }
    try:
        product_id = db.create_product(product)
        return jsonify({"ok": True, "id": product_id}), 201
    except Exception as exc:
        print("Mahsulot qo'shishda xato:", exc)
        return jsonify({"ok": False, "error": "Mahsulotni saqlab bo'lmadi."}), 503


@app.route("/api/products/<int:product_id>", methods=["DELETE"])
def remove_product(product_id):
    error = admin_error()
    if error:
        return error
    try:
        if not db.delete_product(product_id):
            return jsonify({"ok": False, "error": "Mahsulot topilmadi."}), 404
        return jsonify({"ok": True})
    except Exception as exc:
        print("Mahsulotni o'chirishda xato:", exc)
        return jsonify({"ok": False, "error": "Mahsulotni o'chirib bo'lmadi."}), 503


@app.route("/api/products/reset", methods=["POST"])
def reset_products_route():
    error = admin_error()
    if error:
        return error
    try:
        db.reset_products()
        return jsonify({"ok": True})
    except Exception as exc:
        print("Namunaviy mahsulotlarni tiklashda xato:", exc)
        return jsonify({"ok": False, "error": "Namunaviy mahsulotlarni tiklab bo'lmadi."}), 503


@app.route("/api/admin/records", methods=["GET"])
def admin_records():
    error = admin_error()
    if error:
        return error
    try:
        return jsonify({
            "orders": db.get_orders(),
            "users": db.get_users(),
            "logins": db.get_login_events(),
        })
    except Exception as exc:
        print("Admin ma'lumotlarini yuklashda xato:", exc)
        return jsonify({"ok": False, "error": "Saqlangan ma'lumotlarni yuklab bo'lmadi."}), 503


@app.route("/api/orders", methods=["POST"])
def create_order_route():
    data = request.get_json(silent=True) or {}

    customer_name = str(data.get("customer_name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    address = str(data.get("address", "")).strip()
    items = data.get("items") or []

    if not customer_name or not phone or not address or not isinstance(items, list) or not items:
        return jsonify({"ok": False, "error": "Ma'lumotlar to'liq emas"}), 400

    try:
        order = db.create_order(
            customer_name,
            phone,
            address,
            items,
            user_id=session.get("user_id"),
        )
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 409
    except Exception as exc:
        print("Buyurtmani bazaga saqlashda xato:", exc)
        return jsonify({
            "ok": False,
            "error": f"Buyurtmani saqlab bo'lmadi: {exc}",
        }), 503

    order_payload = {
        "customer_name": customer_name,
        "phone": phone,
        "address": address,
        "total_price": order["total_price"],
        "items": order["items"],
    }
    telegram_sent, telegram_error = notify_telegram(order_payload, order_id=order["id"])

    return jsonify({
        "ok": True,
        "message": "Buyurtma qabul qilindi",
        "order_id": order["id"],
        "total_price": order["total_price"],
        "telegram_sent": telegram_sent,
        "telegram_error": telegram_error,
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