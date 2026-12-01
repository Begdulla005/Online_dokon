import json
import pymysql
from pymysql.cursors import DictCursor
from werkzeug.security import check_password_hash, generate_password_hash

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "online_dokon",
    "charset": "utf8mb4",
    "cursorclass": DictCursor,
    "autocommit": True,
}


def get_connection(include_db=True):
    cfg = dict(DB_CONFIG)
    if not include_db:
        cfg.pop("database", None)
    return pymysql.connect(**cfg)


def init_db():
    conn = get_connection(include_db=False)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE DATABASE IF NOT EXISTS online_dokon "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()

    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    contact VARCHAR(255) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    role VARCHAR(32) NOT NULL DEFAULT 'user',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    cat VARCHAR(120) NOT NULL,
                    price BIGINT NOT NULL DEFAULT 0,
                    old_price BIGINT NULL,
                    emoji VARCHAR(32) NULL,
                    color VARCHAR(32) NULL,
                    image TEXT NULL,
                    description TEXT NULL,
                    stock INT NOT NULL DEFAULT 10
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    customer_name VARCHAR(255) NOT NULL,
                    phone VARCHAR(60) NOT NULL,
                    address TEXT NOT NULL,
                    total_price BIGINT NOT NULL DEFAULT 0,
                    status VARCHAR(50) NOT NULL DEFAULT 'new',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS order_items (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    order_id INT NOT NULL,
                    product_id INT NULL,
                    product_name VARCHAR(255) NOT NULL,
                    price BIGINT NOT NULL DEFAULT 0,
                    qty INT NOT NULL DEFAULT 1,
                    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
    finally:
        conn.close()


def register_user(name, contact, password, role="user"):
    clean_name = (name or "").strip()
    clean_contact = (contact or "").strip().lower()
    password_hash = generate_password_hash(password)

    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE contact = %s", (clean_contact,))
            if cur.fetchone():
                return None, "Bu telefon yoki email bilan akkount allaqachon mavjud."

            cur.execute(
                """
                INSERT INTO users (name, contact, password_hash, role)
                VALUES (%s, %s, %s, %s)
                """,
                (clean_name, clean_contact, password_hash, role),
            )
            user_id = cur.lastrowid
            cur.execute(
                "SELECT id, name, contact, role, created_at FROM users WHERE id = %s",
                (user_id,),
            )
            return cur.fetchone(), None
    finally:
        conn.close()


def authenticate_user(contact, password):
    clean_contact = (contact or "").strip().lower()
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, contact, password_hash, role, created_at FROM users WHERE contact = %s",
                (clean_contact,),
            )
            user = cur.fetchone()
            if not user or not check_password_hash(user["password_hash"], password or ""):
                return None
            user.pop("password_hash", None)
            return user
    finally:
        conn.close()


def get_products():
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, cat, price, old_price, emoji, color, image, description, stock "
                "FROM products ORDER BY id ASC"
            )
            return cur.fetchall()
    finally:
        conn.close()


def create_order(customer_name, phone, address, total_price, items):
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO orders (customer_name, phone, address, total_price)
                VALUES (%s, %s, %s, %s)
                """,
                (customer_name, phone, address, int(total_price or 0)),
            )
            order_id = cur.lastrowid

            for item in items or []:
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, price, qty)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        order_id,
                        item.get("id"),
                        str(item.get("name", "Mahsulot")),
                        int(item.get("price", 0)),
                        int(item.get("qty", 1)),
                    ),
                )

            return order_id
    finally:
        conn.close()


def get_orders():
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM orders ORDER BY id DESC")
            orders = cur.fetchall()
            for o in orders:
                cur.execute(
                    "SELECT * FROM order_items WHERE order_id = %s ORDER BY id ASC",
                    (o["id"],),
                )
                o["items"] = cur.fetchall()
            return orders
    finally:
        conn.close()