import os
import socket
import sqlite3
import tempfile
from datetime import datetime, timezone
from flask import Flask, jsonify, redirect, render_template_string, request, url_for

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:
    psycopg2 = None
    RealDictCursor = None

app = Flask(__name__)

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
BANNER_MESSAGE = os.getenv("BANNER_MESSAGE", "Fresh Hot Pizza on Kubernetes & Render!")
DATABASE_URL = os.getenv("DATABASE_URL", "")

SEED_PIZZAS = [
    ("Margherita", "San Marzano tomato sauce, mozzarella, fresh basil", 28.00),
    ("Pepperoni", "Tomato sauce, mozzarella, crispy pepperoni", 34.00),
    ("Quattro Formaggi", "Mozzarella, gorgonzola, parmesan, goat cheese", 36.00),
    ("Diavola", "Spicy salami, chili flakes, mozzarella, tomato sauce", 35.00),
    ("Capricciosa", "Ham, mushrooms, artichokes, olives, mozzarella", 37.00),
]


def is_postgres() -> bool:
    return bool(DATABASE_URL and DATABASE_URL.startswith(("postgres://", "postgresql://")))


def get_db_connection():
    if is_postgres():
        dsn = DATABASE_URL.replace("postgres://", "postgresql://", 1)
        return psycopg2.connect(dsn, connect_timeout=3)
    db_path = os.getenv("SQLITE_PATH", os.path.join(tempfile.gettempdir(), "pizzawsb.db"))
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        if is_postgres():
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pizzas (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    description TEXT NOT NULL,
                    price NUMERIC(8, 2) NOT NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id SERIAL PRIMARY KEY,
                    customer_name VARCHAR(120) NOT NULL,
                    pizza_name VARCHAR(100) NOT NULL,
                    quantity INTEGER NOT NULL DEFAULT 1,
                    served_by VARCHAR(120) NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
            for name, desc, price in SEED_PIZZAS:
                cur.execute(
                    """
                    INSERT INTO pizzas (name, description, price)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (name) DO NOTHING;
                    """,
                    (name, desc, price),
                )
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS pizzas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL,
                    price REAL NOT NULL
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_name TEXT NOT NULL,
                    pizza_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL DEFAULT 1,
                    served_by TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            for name, desc, price in SEED_PIZZAS:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO pizzas (name, description, price)
                    VALUES (?, ?, ?);
                    """,
                    (name, desc, price),
                )
        conn.commit()
    finally:
        conn.close()


def db_health() -> tuple[bool, str]:
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1;")
        conn.close()
        return True, "postgresql" if is_postgres() else "sqlite-fallback"
    except Exception as exc:
        return False, f"error: {exc}"


HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>PizzaWSB — Cloud & Kubernetes Demo</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #faf7f2; color: #1f2937; }
    header { background: #b91c1c; color: #fff; padding: 1.5rem 2rem; }
    header h1 { margin: 0; font-size: 1.8rem; }
    .meta { background: #111827; color: #e5e7eb; padding: 0.75rem 2rem; font-size: 0.9rem; display: flex; flex-wrap: wrap; gap: 1.5rem; }
    .meta span strong { color: #fbbf24; }
    main { max-width: 960px; margin: 2rem auto; padding: 0 1.25rem; display: grid; gap: 2rem; }
    .card { background: #fff; border-radius: 10px; padding: 1.5rem; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
    table { width: 100%; border-collapse: collapse; }
    th, td { text-align: left; padding: 0.65rem; border-bottom: 1px solid #e5e7eb; }
    form { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: flex-end; }
    label { display: flex; flex-direction: column; font-size: 0.85rem; font-weight: 600; gap: 0.25rem; }
    input, select, button { padding: 0.5rem 0.75rem; border-radius: 6px; border: 1px solid #d1d5db; font-size: 0.95rem; }
    button { background: #b91c1c; color: #fff; border: none; cursor: pointer; font-weight: 600; }
    button:hover { background: #991b1b; }
    .badge { display: inline-block; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.8rem; background: #dcfce7; color: #166534; }
    .badge.err { background: #fee2e2; color: #991b1b; }
  </style>
</head>
<body>
  <header>
    <h1>PizzaWSB</h1>
    <p style="margin:0.35rem 0 0;">{{ banner }}</p>
  </header>
  <div class="meta">
    <span>Pod / Host: <strong>{{ hostname }}</strong></span>
    <span>Version: <strong>{{ version }}</strong></span>
    <span>Database: <span class="badge {{ '' if db_ok else 'err' }}">{{ db_info }}</span></span>
  </div>
  <main>
    <section class="card">
      <h2>Menu</h2>
      <table>
        <thead><tr><th>Pizza</th><th>Ingredients</th><th>Price (PLN)</th></tr></thead>
        <tbody>
          {% for p in pizzas %}
          <tr><td><strong>{{ p['name'] }}</strong></td><td>{{ p['description'] }}</td><td>{{ "%.2f"|format(p['price']|float) }}</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </section>

    <section class="card">
      <h2>Place an Order</h2>
      <form method="post" action="/order">
        <label>Your Name
          <input type="text" name="customer_name" required placeholder="Jan Kowalski">
        </label>
        <label>Pizza
          <select name="pizza_name">
            {% for p in pizzas %}
            <option value="{{ p['name'] }}">{{ p['name'] }}</option>
            {% endfor %}
          </select>
        </label>
        <label>Qty
          <input type="number" name="quantity" value="1" min="1" max="20">
        </label>
        <button type="submit">Order Now</button>
      </form>
    </section>

    <section class="card">
      <h2>Recent Orders</h2>
      {% if orders %}
      <table>
        <thead><tr><th>#</th><th>Customer</th><th>Pizza</th><th>Qty</th><th>Served By Pod</th></tr></thead>
        <tbody>
          {% for o in orders %}
          <tr><td>{{ o['id'] }}</td><td>{{ o['customer_name'] }}</td><td>{{ o['pizza_name'] }}</td><td>{{ o['quantity'] }}</td><td><code>{{ o['served_by'] }}</code></td></tr>
          {% endfor %}
        </tbody>
      </table>
      {% else %}
      <p>No orders yet. Place the first order above!</p>
      {% endif %}
    </section>
  </main>
</body>
</html>
"""


@app.route("/")
def index():
    hostname = socket.gethostname()
    version = os.getenv("APP_VERSION", APP_VERSION)
    banner = os.getenv("BANNER_MESSAGE", BANNER_MESSAGE)
    db_ok, db_info = db_health()
    pizzas = []
    orders = []
    if db_ok:
        try:
            init_db()
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor) if is_postgres() else conn.cursor()
            cur.execute("SELECT id, name, description, price FROM pizzas ORDER BY id;")
            pizzas = [dict(r) for r in cur.fetchall()]
            cur.execute(
                "SELECT id, customer_name, pizza_name, quantity, served_by, created_at "
                "FROM orders ORDER BY id DESC LIMIT 15;"
            )
            orders = [dict(r) for r in cur.fetchall()]
            conn.close()
        except Exception as exc:
            db_ok = False
            db_info = f"error: {exc}"
    return render_template_string(
        HTML_TEMPLATE,
        hostname=hostname,
        version=version,
        banner=banner,
        db_ok=db_ok,
        db_info=db_info,
        pizzas=pizzas,
        orders=orders,
    )


@app.route("/order", methods=["POST"])
def create_order_form():
    customer_name = request.form.get("customer_name", "").strip()
    pizza_name = request.form.get("pizza_name", "Margherita").strip()
    quantity = int(request.form.get("quantity", 1))
    if customer_name:
        init_db()
        conn = get_db_connection()
        cur = conn.cursor()
        if is_postgres():
            cur.execute(
                "INSERT INTO orders (customer_name, pizza_name, quantity, served_by) VALUES (%s, %s, %s, %s);",
                (customer_name, pizza_name, quantity, socket.gethostname()),
            )
        else:
            cur.execute(
                "INSERT INTO orders (customer_name, pizza_name, quantity, served_by, created_at) VALUES (?, ?, ?, ?, ?);",
                (
                    customer_name,
                    pizza_name,
                    quantity,
                    socket.gethostname(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        conn.commit()
        conn.close()
    return redirect(url_for("index"))


@app.route("/health")
@app.route("/healthz")
def health():
    ok, info = db_health()
    status_code = 200 if ok else 503
    return (
        jsonify(
            {
                "status": "ok" if ok else "degraded",
                "database": info,
                "hostname": socket.gethostname(),
                "version": os.getenv("APP_VERSION", APP_VERSION),
            }
        ),
        status_code,
    )


@app.route("/api/info")
def api_info():
    ok, info = db_health()
    return jsonify(
        {
            "app": "PizzaWSB",
            "version": os.getenv("APP_VERSION", APP_VERSION),
            "banner": os.getenv("BANNER_MESSAGE", BANNER_MESSAGE),
            "hostname": socket.gethostname(),
            "database": info,
            "db_ok": ok,
        }
    )


@app.route("/api/pizzas")
def api_pizzas():
    init_db()
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor) if is_postgres() else conn.cursor()
    cur.execute("SELECT id, name, description, price FROM pizzas ORDER BY id;")
    rows = [dict(r) for r in cur.fetchall()]
    for r in rows:
        r["price"] = float(r["price"])
    conn.close()
    return jsonify({"hostname": socket.gethostname(), "pizzas": rows})


if __name__ == "__main__":
    init_db()
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port)
