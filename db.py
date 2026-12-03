import pymysql
from pymysql.cursors import DictCursor
from werkzeug.security import check_password_hash, generate_password_hash
import config

DB_CONFIG = {
    "host": config.DB_HOST,
    "port": config.DB_PORT,
    "user": config.DB_USER,
    "password": config.DB_PASSWORD,
    "database": config.DB_NAME,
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
                f"CREATE DATABASE IF NOT EXISTS `{config.DB_NAME}` "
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
                    contact VARCHAR(190) NOT NULL UNIQUE,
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
                    user_id INT NULL,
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

            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_login_events (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    logged_in_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cur.execute("SHOW COLUMNS FROM products")
            product_columns = {row["Field"] for row in cur.fetchall()}
            for column, definition in (
                ("image", "TEXT NULL"),
                ("description", "TEXT NULL"),
                ("stock", "INT NOT NULL DEFAULT 10"),
            ):
                if column not in product_columns:
                    cur.execute(f"ALTER TABLE products ADD COLUMN {column} {definition}")

            cur.execute("SHOW COLUMNS FROM orders")
            order_columns = {row["Field"] for row in cur.fetchall()}
            if "customer_name" not in order_columns and "name" in order_columns:
                cur.execute(
                    "ALTER TABLE orders CHANGE COLUMN name customer_name VARCHAR(255) NOT NULL"
                )
                order_columns.remove("name")
                order_columns.add("customer_name")
            if "total_price" not in order_columns and "total" in order_columns:
                cur.execute(
                    "ALTER TABLE orders CHANGE COLUMN total total_price BIGINT NOT NULL DEFAULT 0"
                )
                order_columns.remove("total")
                order_columns.add("total_price")
            if "status" not in order_columns:
                cur.execute(
                    "ALTER TABLE orders ADD COLUMN status VARCHAR(50) NOT NULL DEFAULT 'new'"
                )
            if "user_id" not in order_columns:
                cur.execute("ALTER TABLE orders ADD COLUMN user_id INT NULL")
            if "phone" not in order_columns:
                cur.execute("ALTER TABLE orders ADD COLUMN phone VARCHAR(60) NOT NULL DEFAULT ''")
            if "address" not in order_columns:
                cur.execute("ALTER TABLE orders ADD COLUMN address TEXT NOT NULL")

            cur.execute("SELECT COUNT(*) AS count FROM products")
            if cur.fetchone()["count"] == 0:
                _insert_sample_products(cur)
    finally:
        conn.close()


SAMPLE_PRODUCTS = [
    (2, "Keramika choynak", "Uy-ro'zg'or buyumlari", 129000, 160000, "🫖", "", "https://images.unsplash.com/photo-1576092768241-dec231879fc3?auto=format&fit=crop&w=700&q=80", "Issiqlikni uzoq saqlovchi sifatli keramika choynak, kundalik foydalanish uchun qulay.", 14),
    (3, "Termos", "Uy-ro'zg'or buyumlari", 219000, None, "🫙", "", "https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=700&q=80", "Zanglamaydigan po'latdan ishlangan termos, ichimlik haroratini uzoq saqlaydi.", 9),
    (4, "Quloqchin", "Elektronika", 149000, 185000, "🎧", "", "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=700&q=80", "Toza ovozli simsiz quloqchin, safar, ish va kundalik tinglash uchun mos.", 20),
    (5, "Smart soat", "Aksessuarlar", 489000, 560000, "⌚", "", "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=700&q=80", "Zamonaviy aqlli soat.", 7),
    (6, "Pro Smartfon X12", "Telefonlar", 3450000, 3800000, "📱", "", "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=700&q=80", "Yorqin ekranli zamonaviy smartfon.", 6),
    (7, "Ultrabook 15 Pro", "Kompyuterlar", 6890000, None, "💻", "", "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=700&q=80", "Ish va o'qish uchun yengil noutbuk.", 5),
    (8, "Klassik Kurtka", "Kiyim-kechak", 320000, 390000, "👔", "", "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=700&q=80", "Qulay va mustahkam kurtka.", 12),
    (9, "Minimal Ryukzak", "Boshqa mahsulotlar", 195000, None, "🎒", "", "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=700&q=80", "Kundalik foydalanish uchun ryukzak.", 15),
]


def _insert_sample_products(cur):
    cur.executemany(
        """
        INSERT INTO products
            (id, name, cat, price, old_price, emoji, color, image, description, stock)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        SAMPLE_PRODUCTS,
    )


def register_user(name, contact, password, role="user"):
    clean_name = (name or "").strip()
    clean_contact = (contact or "").strip().lower()
    if len(clean_contact) > 190:
        return None, "Telefon raqami yoki email juda uzun."
    password_hash = generate_password_hash(password)

    conn = get_connection(include_db=True)
    try:
        conn.begin()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE contact = %s", (clean_contact,))
            if cur.fetchone():
                conn.rollback()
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
                "INSERT INTO user_login_events (user_id) VALUES (%s)",
                (user_id,),
            )
            cur.execute(
                "SELECT id, name, contact, role, created_at FROM users WHERE id = %s",
                (user_id,),
            )
            user = cur.fetchone()
        conn.commit()
        return user, None
    except Exception:
        conn.rollback()
        raise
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


def get_user_by_id(user_id):
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, contact, role, created_at FROM users WHERE id = %s",
                (user_id,),
            )
            return cur.fetchone()
    finally:
        conn.close()


def record_login(user_id):
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO user_login_events (user_id) VALUES (%s)",
                (user_id,),
            )
    finally:
        conn.close()


def get_users():
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, contact, role, created_at FROM users ORDER BY id DESC"
            )
            return cur.fetchall()
    finally:
        conn.close()


def get_login_events():
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.id, u.name, u.contact, e.logged_in_at
                FROM user_login_events e
                JOIN users u ON u.id = e.user_id
                ORDER BY e.id DESC
                LIMIT 100
                """
            )
            return cur.fetchall()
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


def create_product(product):
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO products (name, cat, price, old_price, emoji, image, description, stock)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    product["name"],
                    product["cat"],
                    product["price"],
                    product["old_price"],
                    product["emoji"],
                    product["image"],
                    product["description"],
                    product["stock"],
                ),
            )
            return cur.lastrowid
    finally:
        conn.close()


def delete_product(product_id):
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM products WHERE id = %s", (product_id,))
            return cur.rowcount > 0
    finally:
        conn.close()


def reset_products():
    conn = get_connection(include_db=True)
    try:
        conn.begin()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM products")
            _insert_sample_products(cur)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_order(customer_name, phone, address, items, user_id=None):
    conn = get_connection(include_db=True)
    try:
        conn.begin()
        with conn.cursor() as cur:
            if not isinstance(items, list) or not items:
                raise ValueError("Savatchada mahsulot yo'q.")

            quantities = {}
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError("Savatchadagi mahsulot ma'lumoti noto'g'ri.")
                try:
                    if isinstance(item.get("id"), bool) or isinstance(item.get("qty", 1), bool):
                        raise ValueError
                    product_id = int(item.get("id"))
                    quantity = int(item.get("qty", 1))
                except (TypeError, ValueError):
                    raise ValueError("Mahsulot yoki miqdor noto'g'ri.")
                if product_id <= 0 or quantity <= 0:
                    raise ValueError("Mahsulot yoki miqdor noto'g'ri.")
                quantities[product_id] = quantities.get(product_id, 0) + quantity

            checked_items = []
            total = 0
            for product_id, quantity in quantities.items():
                cur.execute(
                    "SELECT id, name, price, stock FROM products WHERE id = %s FOR UPDATE",
                    (product_id,),
                )
                product = cur.fetchone()
                if not product:
                    raise ValueError(
                        f"ID={product_id} mahsulot bazada topilmadi. Sahifani yangilang."
                    )
                if quantity > int(product["stock"]):
                    raise ValueError(
                        f"{product['name']} mahsulotidan omborda yetarli miqdor yo'q."
                    )

                unit_price = int(product["price"])
                total += unit_price * quantity
                checked_items.append((product, quantity, unit_price))

            cur.execute(
                """
                INSERT INTO orders (user_id, customer_name, phone, address, total_price, created_at)
                VALUES (%s, %s, %s, %s, %s, NOW())
                """,
                (user_id, customer_name, phone, address, total),
            )
            order_id = cur.lastrowid

            for product, quantity, unit_price in checked_items:
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, price, qty)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        order_id,
                        product["id"],
                        product["name"],
                        unit_price,
                        quantity,
                    ),
                )
                cur.execute(
                    "UPDATE products SET stock = stock - %s WHERE id = %s",
                    (quantity, product["id"]),
                )
        conn.commit()
        return {
            "id": order_id,
            "total_price": total,
            "items": [
                {"name": product["name"], "qty": quantity}
                for product, quantity, _ in checked_items
            ],
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_orders():
    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT o.*, u.name AS account_name, u.contact AS account_contact
                FROM orders o
                LEFT JOIN users u ON u.id = o.user_id
                ORDER BY o.id DESC
                """
            )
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