"""
IMS Pro – Flask Web Application
Run: python app.py
Visit: http://localhost:5000

Email Configuration (set environment variables before running):
  MAIL_USERNAME  – Gmail address used to send emails
  MAIL_PASSWORD  – Gmail App Password (not your normal Gmail password)
  ADMIN_EMAIL    – Admin email to receive new-order notifications
"""
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_mail import Mail, Message
import sqlite3, os, hashlib, json, threading
from functools import wraps
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "instance", "ims.db")

app = Flask(__name__)
app.secret_key = "ims_pro_secret_2025"

# ── Email Configuration ───────────────────────────────────────────────────────
app.config["MAIL_SERVER"]         = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"]           = int(os.environ.get("MAIL_PORT", 587))
app.config["MAIL_USE_TLS"]        = True
app.config["MAIL_USERNAME"]       = os.environ.get("MAIL_USERNAME", "ss7219487@gmail.com")
app.config["MAIL_PASSWORD"]       = os.environ.get("MAIL_PASSWORD", "ctfd ajwz wing tbox")
app.config["MAIL_DEFAULT_SENDER"] = os.environ.get("MAIL_USERNAME", "ss7219487@gmail.com")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "ss7219487@gmail.com")

mail = Mail(app)

# ── Database ──────────────────────────────────────────────────────────────────
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(pwd):
    return hashlib.sha256(pwd.encode()).hexdigest()

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = get_conn(); cur = con.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS employee(
            eid INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, email TEXT UNIQUE, gender TEXT, contact TEXT,
            dob TEXT, doj TEXT, pass TEXT, utype TEXT, address TEXT, salary TEXT);

        CREATE TABLE IF NOT EXISTS supplier(
            invoice INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, contact TEXT, desc TEXT);

        CREATE TABLE IF NOT EXISTS category(
            cid INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE);

        CREATE TABLE IF NOT EXISTS product(
            pid INTEGER PRIMARY KEY AUTOINCREMENT,
            Category TEXT, Supplier TEXT, name TEXT,
            price REAL, qty INTEGER, status TEXT DEFAULT 'Active');

        CREATE TABLE IF NOT EXISTS customers(
            cust_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            phone TEXT, address TEXT, password TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP);

        CREATE TABLE IF NOT EXISTS orders(
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            cust_id INTEGER, total_amount REAL,
            status TEXT DEFAULT 'Pending',
            order_date TEXT DEFAULT CURRENT_TIMESTAMP,
            delivery_name TEXT,
            delivery_phone TEXT,
            delivery_address TEXT,
            payment_method TEXT DEFAULT 'Cash on Delivery',
            FOREIGN KEY(cust_id) REFERENCES customers(cust_id));

        CREATE TABLE IF NOT EXISTS order_items(
            item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER, product_id INTEGER,
            product_name TEXT, price REAL, qty INTEGER,
            FOREIGN KEY(order_id) REFERENCES orders(order_id));
    """)
    # Migrate existing DB if new columns are missing
    existing = [r[1] for r in cur.execute("PRAGMA table_info(orders)").fetchall()]
    for col, defn in [
        ("delivery_name",    "TEXT"),
        ("delivery_phone",   "TEXT"),
        ("delivery_address", "TEXT"),
        ("payment_method",   "TEXT DEFAULT 'Cash on Delivery'"),
    ]:
        if col not in existing:
            cur.execute(f"ALTER TABLE orders ADD COLUMN {col} {defn}")
    con.commit(); con.close()

# ── Email helpers ─────────────────────────────────────────────────────────────
def _send_async(app_ctx, msg):
    with app_ctx:
        try:
            mail.send(msg)
        except Exception as e:
            print(f"[Email Error] {e}")

def send_email_async(subject, recipients, html_body):
    if not app.config.get("MAIL_USERNAME"):
        print("[Email] MAIL_USERNAME not configured – skipping.")
        return
    msg = Message(subject=subject, recipients=recipients, html=html_body)
    t = threading.Thread(target=_send_async, args=(app.app_context(), msg))
    t.start()

def build_order_email(order_id, delivery_name, delivery_address, delivery_phone,
                       payment_method, items, total, discount, net, headline, extra_note=""):
    rows = "".join(
        f'<tr><td style="padding:8px 12px;border-bottom:1px solid #eee">{it["product_name"] if "product_name" in it else it["name"]}</td>'
        f'<td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:center">{it["qty"]}</td>'
        f'<td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right">&#8377;{float(it["price"]):.2f}</td>'
        f'<td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right;font-weight:bold">&#8377;{float(it["price"])*int(it["qty"]):.2f}</td></tr>'
        for it in items)
    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;background:#f9fafb;padding:20px">
      <div style="background:#4f46e5;color:white;padding:24px 28px;border-radius:10px 10px 0 0">
        <h2 style="margin:0;font-size:22px">&#128230; IMS Pro Shop</h2>
        <p style="margin:6px 0 0;opacity:.85;font-size:15px">{headline}</p>
      </div>
      <div style="background:#fff;padding:28px;border:1px solid #e5e7eb;border-top:none;border-radius:0 0 10px 10px">
        <p style="color:#374151;margin-top:0">Hi <strong>{delivery_name}</strong>,</p>
        {"<p style='color:#374151'>"+extra_note+"</p>" if extra_note else ""}
        <div style="background:#f3f4f6;border-radius:8px;padding:16px;margin:16px 0">
          <p style="margin:0 0 8px;font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.05em">Order Details</p>
          <p style="margin:4px 0;color:#111827"><strong>Order ID:</strong> <span style="color:#4f46e5">#{order_id}</span></p>
          <p style="margin:4px 0;color:#111827"><strong>Delivery Address:</strong> {delivery_address}</p>
          <p style="margin:4px 0;color:#111827"><strong>Phone:</strong> {delivery_phone}</p>
          <p style="margin:4px 0;color:#111827"><strong>Payment Method:</strong> {payment_method}</p>
        </div>
        <table style="width:100%;border-collapse:collapse">
          <thead><tr style="background:#f9fafb">
            <th style="padding:10px 12px;text-align:left;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Product</th>
            <th style="padding:10px 12px;text-align:center;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Qty</th>
            <th style="padding:10px 12px;text-align:right;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Unit Price</th>
            <th style="padding:10px 12px;text-align:right;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Subtotal</th>
          </tr></thead>
          <tbody>{rows}</tbody>
        </table>
        <div style="margin-top:16px;border-top:2px solid #e5e7eb;padding-top:14px;text-align:right">
          <p style="margin:4px 0;color:#6b7280;font-size:14px">Subtotal: &#8377;{total:.2f}</p>
          <p style="margin:4px 0;color:#059669;font-size:14px">Discount (5%): &minus;&#8377;{discount:.2f}</p>
          <p style="margin:4px 0;font-size:20px;font-weight:bold;color:#111827">Total Payable: &#8377;{net:.2f}</p>
        </div>
        <p style="margin-top:28px;font-size:13px;color:#9ca3af;text-align:center;border-top:1px solid #f3f4f6;padding-top:16px">
          Thank you for shopping with <strong>IMS Pro</strong>!<br>
          For any queries, please reply to this email.
        </p>
      </div>
    </div>"""

# ── Auth helpers ──────────────────────────────────────────────────────────────
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def customer_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "customer":
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# ═════════════════════════════════════════════════════════════════════════════
# AUTH ROUTES
# ═════════════════════════════════════════════════════════════════════════════
@app.route("/", methods=["GET","POST"])
def login():
    if session.get("role") == "admin":   return redirect(url_for("dashboard"))
    if session.get("role") == "customer": return redirect(url_for("shop"))

    if request.method == "POST":
        action = request.form.get("action")

        if action == "admin_login":
            u = request.form.get("username","").strip()
            p = request.form.get("password","").strip()
            if u == "admin" and p == "admin123":
                session["role"] = "admin"; session["name"] = "Admin User"
                return redirect(url_for("dashboard"))
            flash("Invalid admin credentials.", "error")

        elif action == "customer_login":
            email = request.form.get("email","").strip()
            pwd   = request.form.get("password","").strip()
            con = get_conn(); cur = con.cursor()
            cur.execute("SELECT * FROM customers WHERE email=? AND password=?",
                        (email, hash_password(pwd)))
            row = cur.fetchone(); con.close()
            if row:
                session.update(role="customer", cust_id=row["cust_id"],
                               name=row["name"], email=row["email"])
                return redirect(url_for("shop"))
            flash("Invalid email or password.", "error")

        elif action == "customer_signup":
            name  = request.form.get("name","").strip()
            email = request.form.get("email","").strip()
            phone = request.form.get("phone","").strip()
            pwd   = request.form.get("password","").strip()
            cpwd  = request.form.get("confirm_password","").strip()
            if not all([name, email, pwd, cpwd]):
                flash("All fields are required.", "error")
            elif pwd != cpwd:
                flash("Passwords do not match.", "error")
            elif len(pwd) < 6:
                flash("Password must be at least 6 characters.", "error")
            else:
                try:
                    con = get_conn(); cur = con.cursor()
                    cur.execute("INSERT INTO customers(name,email,phone,password) VALUES(?,?,?,?)",
                                (name, email, phone, hash_password(pwd)))
                    con.commit(); cid = cur.lastrowid; con.close()
                    session.update(role="customer", cust_id=cid, name=name, email=email)
                    return redirect(url_for("shop"))
                except sqlite3.IntegrityError:
                    flash("Email already registered.", "error")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ═════════════════════════════════════════════════════════════════════════════
# ADMIN ROUTES
# ═════════════════════════════════════════════════════════════════════════════
@app.route("/admin/dashboard")
@admin_required
def dashboard():
    con = get_conn(); cur = con.cursor()
    stats = {}
    for tbl, key in [("employee","employees"),("supplier","suppliers"),
                      ("category","categories"),("product","products")]:
        cur.execute(f"SELECT COUNT(*) as c FROM {tbl}")
        stats[key] = cur.fetchone()["c"]
    cur.execute("""SELECT o.order_id, c.name, c.email,
                          printf('%.2f', o.total_amount) as total,
                          o.status, o.order_date
                   FROM orders o JOIN customers c ON o.cust_id=c.cust_id
                   ORDER BY o.order_id DESC LIMIT 20""")
    recent_orders = [dict(r) for r in cur.fetchall()]
    cur.execute("""SELECT strftime('%Y-%m', order_date) as month, SUM(total_amount) as total
                   FROM orders GROUP BY month ORDER BY month DESC LIMIT 6""")
    chart_raw = cur.fetchall(); con.close()
    chart_labels = [r["month"] for r in reversed(chart_raw)]
    chart_values = [round(r["total"],2) for r in reversed(chart_raw)]
    return render_template("admin/dashboard.html", stats=stats, recent_orders=recent_orders,
                           chart_labels=json.dumps(chart_labels), chart_values=json.dumps(chart_values))

@app.route("/admin/employees")
@admin_required
def employees():
    q = request.args.get("q","").strip(); by = request.args.get("by","name")
    con = get_conn(); cur = con.cursor()
    if q:
        col = {"name":"name","email":"email","contact":"contact"}.get(by,"name")
        cur.execute(f"SELECT * FROM employee WHERE {col} LIKE ?", (f"%{q}%",))
    else:
        cur.execute("SELECT * FROM employee ORDER BY eid DESC")
    rows = [dict(r) for r in cur.fetchall()]; con.close()
    return render_template("admin/employees.html", employees=rows, q=q, by=by)

@app.route("/admin/employees/save", methods=["POST"])
@admin_required
def employee_save():
    d = request.form; eid = d.get("eid","").strip()
    try:
        con = get_conn(); cur = con.cursor()
        if eid:
            cur.execute("UPDATE employee SET name=?,email=?,gender=?,contact=?,dob=?,doj=?,pass=?,utype=?,address=?,salary=? WHERE eid=?",
                        (d["name"],d["email"],d["gender"],d["contact"],d["dob"],d["doj"],d["pass"],d["utype"],d["address"],d["salary"],eid))
            flash("Employee updated!", "success")
        else:
            cur.execute("INSERT INTO employee(name,email,gender,contact,dob,doj,pass,utype,address,salary) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (d["name"],d["email"],d["gender"],d["contact"],d["dob"],d["doj"],d["pass"],d["utype"],d["address"],d["salary"]))
            flash("Employee added!", "success")
        con.commit(); con.close()
    except sqlite3.IntegrityError: flash("Email already exists.", "error")
    except Exception as ex: flash(str(ex), "error")
    return redirect(url_for("employees"))

@app.route("/admin/employees/delete/<int:eid>", methods=["POST"])
@admin_required
def employee_delete(eid):
    con = get_conn(); cur = con.cursor()
    cur.execute("DELETE FROM employee WHERE eid=?", (eid,))
    con.commit(); con.close(); flash("Employee deleted.", "warning")
    return redirect(url_for("employees"))

@app.route("/admin/suppliers")
@admin_required
def suppliers():
    q = request.args.get("q","").strip()
    con = get_conn(); cur = con.cursor()
    if q: cur.execute("SELECT * FROM supplier WHERE invoice=? OR name LIKE ?", (q, f"%{q}%"))
    else: cur.execute("SELECT * FROM supplier ORDER BY invoice DESC")
    rows = [dict(r) for r in cur.fetchall()]; con.close()
    return render_template("admin/suppliers.html", suppliers=rows, q=q)

@app.route("/admin/suppliers/save", methods=["POST"])
@admin_required
def supplier_save():
    d = request.form; inv = d.get("invoice","").strip()
    try:
        con = get_conn(); cur = con.cursor()
        if inv: cur.execute("UPDATE supplier SET name=?,contact=?,desc=? WHERE invoice=?", (d["name"],d["contact"],d["desc"],inv)); flash("Supplier updated!", "success")
        else: cur.execute("INSERT INTO supplier(name,contact,desc) VALUES(?,?,?)", (d["name"],d["contact"],d["desc"])); flash("Supplier added!", "success")
        con.commit(); con.close()
    except Exception as ex: flash(str(ex), "error")
    return redirect(url_for("suppliers"))

@app.route("/admin/suppliers/delete/<int:inv>", methods=["POST"])
@admin_required
def supplier_delete(inv):
    con = get_conn(); cur = con.cursor()
    cur.execute("DELETE FROM supplier WHERE invoice=?", (inv,))
    con.commit(); con.close(); flash("Supplier deleted.", "warning")
    return redirect(url_for("suppliers"))

@app.route("/admin/categories")
@admin_required
def categories():
    con = get_conn(); cur = con.cursor()
    cur.execute("SELECT * FROM category ORDER BY cid DESC")
    rows = [dict(r) for r in cur.fetchall()]; con.close()
    return render_template("admin/categories.html", categories=rows)

@app.route("/admin/categories/save", methods=["POST"])
@admin_required
def category_save():
    name = request.form.get("name","").strip()
    if not name: flash("Category name required.", "error"); return redirect(url_for("categories"))
    try:
        con = get_conn(); cur = con.cursor()
        cur.execute("INSERT INTO category(name) VALUES(?)", (name,))
        con.commit(); con.close(); flash("Category added!", "success")
    except sqlite3.IntegrityError: flash("Category already exists.", "error")
    return redirect(url_for("categories"))

@app.route("/admin/categories/delete/<int:cid>", methods=["POST"])
@admin_required
def category_delete(cid):
    con = get_conn(); cur = con.cursor()
    cur.execute("DELETE FROM category WHERE cid=?", (cid,))
    con.commit(); con.close(); flash("Category deleted.", "warning")
    return redirect(url_for("categories"))

@app.route("/admin/products")
@admin_required
def products():
    q = request.args.get("q","").strip()
    con = get_conn(); cur = con.cursor()
    if q: cur.execute("SELECT * FROM product WHERE name LIKE ? OR Category LIKE ?", (f"%{q}%",f"%{q}%"))
    else: cur.execute("SELECT * FROM product ORDER BY pid DESC")
    rows = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT name FROM category ORDER BY name"); cats = [r["name"] for r in cur.fetchall()]
    cur.execute("SELECT name FROM supplier ORDER BY name"); sups = [r["name"] for r in cur.fetchall()]
    con.close()
    return render_template("admin/products.html", products=rows, categories=cats, suppliers=sups, q=q)

@app.route("/admin/products/save", methods=["POST"])
@admin_required
def product_save():
    d = request.form; pid = d.get("pid","").strip()
    try:
        con = get_conn(); cur = con.cursor()
        if pid:
            cur.execute("UPDATE product SET Category=?,Supplier=?,name=?,price=?,qty=?,status=? WHERE pid=?",
                        (d["category"],d["supplier"],d["name"],d["price"],d["qty"],d["status"],pid))
            flash("Product updated!", "success")
        else:
            cur.execute("INSERT INTO product(Category,Supplier,name,price,qty,status) VALUES(?,?,?,?,?,?)",
                        (d["category"],d["supplier"],d["name"],d["price"],d["qty"],d["status"]))
            flash("Product added!", "success")
        con.commit(); con.close()
    except Exception as ex: flash(str(ex), "error")
    return redirect(url_for("products"))

@app.route("/admin/products/delete/<int:pid>", methods=["POST"])
@admin_required
def product_delete(pid):
    con = get_conn(); cur = con.cursor()
    cur.execute("DELETE FROM product WHERE pid=?", (pid,))
    con.commit(); con.close(); flash("Product deleted.", "warning")
    return redirect(url_for("products"))

# ── Sales & Orders ─────────────────────────────────────────────────────────────
@app.route("/admin/sales")
@admin_required
def sales():
    q = request.args.get("q","").strip(); status = request.args.get("status","")
    con = get_conn(); cur = con.cursor()
    sql = """SELECT o.order_id, c.name, c.email, c.phone,
                    printf('%.2f', o.total_amount) as total, o.status, o.order_date,
                    o.delivery_name, o.delivery_phone, o.delivery_address, o.payment_method
             FROM orders o JOIN customers c ON o.cust_id=c.cust_id WHERE 1=1"""
    params = []
    if q: sql += " AND (c.name LIKE ? OR c.email LIKE ?)"; params += [f"%{q}%", f"%{q}%"]
    if status: sql += " AND o.status=?"; params.append(status)
    sql += " ORDER BY o.order_id DESC"
    cur.execute(sql, params)
    rows = [dict(r) for r in cur.fetchall()]; con.close()
    return render_template("admin/sales.html", orders=rows, q=q, status=status)

@app.route("/admin/sales/order/<int:oid>")
@admin_required
def order_detail(oid):
    con = get_conn(); cur = con.cursor()
    cur.execute("""SELECT o.*, c.name as cname, c.email, c.phone
                   FROM orders o JOIN customers c ON o.cust_id=c.cust_id WHERE o.order_id=?""", (oid,))
    order = dict(cur.fetchone())
    cur.execute("SELECT * FROM order_items WHERE order_id=?", (oid,))
    items = [dict(r) for r in cur.fetchall()]; con.close()
    return jsonify({"order": order, "items": items})

@app.route("/admin/sales/update_status/<int:oid>", methods=["POST"])
@admin_required
def update_order_status(oid):
    new_status = request.form.get("status")
    con = get_conn(); cur = con.cursor()
    cur.execute("""SELECT o.status, o.total_amount, o.delivery_name, o.delivery_phone,
                          o.delivery_address, o.payment_method, c.email, c.name
                   FROM orders o JOIN customers c ON o.cust_id=c.cust_id
                   WHERE o.order_id=?""", (oid,))
    row = cur.fetchone()
    old_status = row["status"] if row else None
    cur.execute("UPDATE orders SET status=? WHERE order_id=?", (new_status, oid))
    cur.execute("SELECT * FROM order_items WHERE order_id=?", (oid,))
    items = [dict(r) for r in cur.fetchall()]
    con.commit(); con.close()
    flash(f"Order #{oid} status updated to {new_status}.", "success")

    # ── Send "Shipped" email to customer ──────────────────────────────────────
    if row and new_status == "Shipped" and old_status != "Shipped":
        total_net = float(row["total_amount"])
        subtotal  = round(total_net / 0.95, 2)
        discount  = round(subtotal * 0.05, 2)
        html = build_order_email(
            order_id       = oid,
            delivery_name  = row["delivery_name"] or row["name"],
            delivery_address = row["delivery_address"] or "—",
            delivery_phone = row["delivery_phone"] or "—",
            payment_method = row["payment_method"] or "—",
            items          = items,
            total          = subtotal,
            discount       = discount,
            net            = total_net,
            headline       = "🚚 Your order has been shipped!",
            extra_note     = f"Great news! Your order <strong>#{oid}</strong> is on its way to you. "
                             "You'll receive it soon at the address provided below."
        )
        send_email_async(
            subject    = f"🚚 Your Order #{oid} Has Been Shipped – IMS Pro",
            recipients = [row["email"]],
            html_body  = html
        )
    return redirect(url_for("sales"))

@app.route("/admin/api/stats")
@admin_required
def api_stats():
    con = get_conn(); cur = con.cursor()
    stats = {}
    for tbl, key in [("employee","employees"),("supplier","suppliers"),
                      ("category","categories"),("product","products")]:
        cur.execute(f"SELECT COUNT(*) as c FROM {tbl}"); stats[key] = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM orders"); stats["orders"] = cur.fetchone()["c"]
    cur.execute("SELECT SUM(total_amount) as t FROM orders WHERE status='Delivered'")
    stats["revenue"] = round(cur.fetchone()["t"] or 0, 2); con.close()
    return jsonify(stats)

# ═════════════════════════════════════════════════════════════════════════════
# CUSTOMER ROUTES
# ═════════════════════════════════════════════════════════════════════════════
@app.route("/shop")
@customer_required
def shop():
    q = request.args.get("q","").strip(); cat = request.args.get("cat","")
    con = get_conn(); cur = con.cursor()
    sql = "SELECT * FROM product WHERE status='Active'"; params = []
    if q: sql += " AND name LIKE ?"; params.append(f"%{q}%")
    if cat: sql += " AND Category=?"; params.append(cat)
    sql += " ORDER BY pid DESC"
    cur.execute(sql, params); prods = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT name FROM category ORDER BY name"); cats = [r["name"] for r in cur.fetchall()]
    con.close()
    return render_template("customer/shop.html", products=prods, categories=cats, q=q, selected_cat=cat)

@app.route("/cart")
@customer_required
def cart():
    cart_items = session.get("cart", [])
    total = sum(i["price"]*i["qty"] for i in cart_items)
    discount = round(total * 0.05, 2); net = round(total - discount, 2)
    return render_template("customer/cart.html", cart=cart_items, total=total, discount=discount, net=net)

@app.route("/cart/add", methods=["POST"])
@customer_required
def cart_add():
    pid = int(request.form.get("pid")); qty = int(request.form.get("qty", 1))
    con = get_conn(); cur = con.cursor()
    cur.execute("SELECT * FROM product WHERE pid=? AND status='Active'", (pid,))
    p = cur.fetchone(); con.close()
    if not p: flash("Product not available.", "error"); return redirect(url_for("shop"))
    cart = session.get("cart", [])
    for item in cart:
        if item["pid"] == pid:
            item["qty"] = min(item["qty"] + qty, p["qty"]); session.modified = True
            flash(f"Updated {p['name']} quantity in cart.", "success")
            return redirect(url_for("shop"))
    cart.append({"pid":p["pid"],"name":p["name"],"price":float(p["price"]),"qty":qty,"max_qty":p["qty"]})
    session["cart"] = cart; flash(f"{p['name']} added to cart!", "success")
    return redirect(url_for("shop"))

@app.route("/cart/remove/<int:pid>", methods=["POST"])
@customer_required
def cart_remove(pid):
    session["cart"] = [i for i in session.get("cart",[]) if i["pid"] != pid]
    flash("Item removed from cart.", "warning"); return redirect(url_for("cart"))

@app.route("/cart/update", methods=["POST"])
@customer_required
def cart_update():
    pid = int(request.form.get("pid")); qty = int(request.form.get("qty", 1))
    cart = session.get("cart", [])
    for item in cart:
        if item["pid"] == pid: item["qty"] = max(1, min(qty, item["max_qty"])); break
    session["cart"] = cart; session.modified = True
    return redirect(url_for("cart"))

# ── Checkout (GET = form, POST = place order + send emails) ───────────────────
@app.route("/checkout", methods=["GET", "POST"])
@customer_required
def checkout():
    cart = session.get("cart", [])
    if not cart: flash("Your cart is empty.", "error"); return redirect(url_for("shop"))

    total = sum(i["price"]*i["qty"] for i in cart)
    discount = round(total * 0.05, 2); net = round(total - discount, 2)

    if request.method == "GET":
        con = get_conn(); cur = con.cursor()
        cur.execute("SELECT * FROM customers WHERE cust_id=?", (session["cust_id"],))
        cust = dict(cur.fetchone()); con.close()
        return render_template("customer/checkout.html",
                               cart=cart, total=total, discount=discount, net=net, cust=cust)

    # POST – validate and place order
    d_name     = request.form.get("delivery_name","").strip()
    d_phone    = request.form.get("delivery_phone","").strip()
    d_address  = request.form.get("delivery_address","").strip()
    pay_method = request.form.get("payment_method","Cash on Delivery").strip()

    if not all([d_name, d_phone, d_address]):
        flash("Please fill in all delivery details.", "error")
        con = get_conn(); cur = con.cursor()
        cur.execute("SELECT * FROM customers WHERE cust_id=?", (session["cust_id"],))
        cust = dict(cur.fetchone()); con.close()
        return render_template("customer/checkout.html",
                               cart=cart, total=total, discount=discount, net=net, cust=cust)
    try:
        con = get_conn(); cur = con.cursor()
        cur.execute("""INSERT INTO orders(cust_id,total_amount,status,
                                          delivery_name,delivery_phone,delivery_address,payment_method)
                       VALUES(?,?,?,?,?,?,?)""",
                    (session["cust_id"], net, "Pending", d_name, d_phone, d_address, pay_method))
        oid = cur.lastrowid
        for item in cart:
            cur.execute("INSERT INTO order_items(order_id,product_id,product_name,price,qty) VALUES(?,?,?,?,?)",
                        (oid, item["pid"], item["name"], item["price"], item["qty"]))
            cur.execute("UPDATE product SET qty=MAX(0,qty-?) WHERE pid=?", (item["qty"], item["pid"]))
        con.commit(); con.close()
        session["cart"] = []

        cust_email = session.get("email","")

        # Email → Customer: order confirmed
        html_cust = build_order_email(
            order_id=oid, delivery_name=d_name, delivery_address=d_address,
            delivery_phone=d_phone, payment_method=pay_method,
            items=[{**i, "product_name": i["name"]} for i in cart],
            total=total, discount=discount, net=net,
            headline="✅ Your order has been placed successfully!",
            extra_note=f"Thank you! We've received your order <strong>#{oid}</strong> and it's now being processed. "
                       "We'll send another email once your order ships."
        )
        send_email_async(f"✅ Order Confirmed #{oid} – IMS Pro", [cust_email], html_cust)

        # Email → Admin: new order alert
        item_rows = "".join(
            f'<tr><td style="padding:6px 10px;border-bottom:1px solid #eee">{it["name"]}</td>'
            f'<td style="padding:6px 10px;border-bottom:1px solid #eee;text-align:center">{it["qty"]}</td>'
            f'<td style="padding:6px 10px;border-bottom:1px solid #eee;text-align:right">&#8377;{it["price"]:.2f}</td>'
            f'<td style="padding:6px 10px;border-bottom:1px solid #eee;text-align:right"><b>&#8377;{it["price"]*it["qty"]:.2f}</b></td></tr>'
            for it in cart)
        html_admin = f"""
        <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;background:#f9fafb;padding:20px">
          <div style="background:#059669;color:white;padding:20px 28px;border-radius:10px 10px 0 0">
            <h2 style="margin:0">&#128722; New Order #{oid}</h2>
            <p style="margin:6px 0 0;opacity:.85">A customer just placed a new order on IMS Pro Shop</p>
          </div>
          <div style="background:#fff;padding:24px;border:1px solid #e5e7eb;border-top:none;border-radius:0 0 10px 10px">
            <div style="background:#f3f4f6;border-radius:8px;padding:16px;margin-bottom:16px">
              <p style="margin:0 0 8px;font-size:12px;color:#6b7280;text-transform:uppercase">Customer Info</p>
              <p style="margin:3px 0"><b>Name:</b> {d_name}</p>
              <p style="margin:3px 0"><b>Email:</b> {cust_email}</p>
              <p style="margin:3px 0"><b>Phone:</b> {d_phone}</p>
              <p style="margin:3px 0"><b>Address:</b> {d_address}</p>
              <p style="margin:3px 0"><b>Payment:</b> {pay_method}</p>
            </div>
            <table style="width:100%;border-collapse:collapse">
              <thead><tr style="background:#f9fafb">
                <th style="padding:8px 10px;text-align:left;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Product</th>
                <th style="padding:8px 10px;text-align:center;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Qty</th>
                <th style="padding:8px 10px;text-align:right;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Price</th>
                <th style="padding:8px 10px;text-align:right;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb">Subtotal</th>
              </tr></thead>
              <tbody>{item_rows}</tbody>
            </table>
            <div style="text-align:right;margin-top:12px;border-top:2px solid #e5e7eb;padding-top:10px">
              <p style="margin:3px 0;color:#6b7280">Subtotal: &#8377;{total:.2f}</p>
              <p style="margin:3px 0;color:#059669">Discount: &minus;&#8377;{discount:.2f}</p>
              <p style="margin:3px 0;font-size:18px;font-weight:bold;color:#111827">Total: &#8377;{net:.2f}</p>
            </div>
            <div style="margin-top:20px;text-align:center">
              <a href="http://localhost:5000/admin/sales"
                 style="background:#4f46e5;color:white;padding:10px 24px;border-radius:6px;text-decoration:none;font-weight:bold">
                View in Admin Panel &#8594;
              </a>
            </div>
          </div>
        </div>"""
        send_email_async(f"&#128722; New Order #{oid} – &#8377;{net:.2f} | IMS Pro", [ADMIN_EMAIL], html_admin)

        flash(f"🎉 Order #{oid} placed successfully! Total: ₹{net:.2f}. Confirmation email sent.", "success")
    except Exception as ex:
        flash(str(ex), "error")
    return redirect(url_for("my_orders"))

@app.route("/orders")
@customer_required
def my_orders():
    con = get_conn(); cur = con.cursor()
    cur.execute("""SELECT o.order_id, o.total_amount, o.status, o.order_date,
                          o.payment_method, COUNT(oi.item_id) as item_count
                   FROM orders o LEFT JOIN order_items oi ON o.order_id=oi.order_id
                   WHERE o.cust_id=? GROUP BY o.order_id ORDER BY o.order_id DESC""",
                (session["cust_id"],))
    orders = [dict(r) for r in cur.fetchall()]; con.close()
    return render_template("customer/orders.html", orders=orders)

@app.route("/orders/<int:oid>")
@customer_required
def order_items_view(oid):
    con = get_conn(); cur = con.cursor()
    cur.execute("SELECT * FROM orders WHERE order_id=? AND cust_id=?", (oid, session["cust_id"]))
    order = cur.fetchone()
    if not order: flash("Order not found.", "error"); return redirect(url_for("my_orders"))
    cur.execute("SELECT * FROM order_items WHERE order_id=?", (oid,))
    items = [dict(r) for r in cur.fetchall()]; con.close()
    return jsonify({"order": dict(order), "items": items})

# ── Run ────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    print("IMS Pro Flask — http://localhost:5000")
    print("Admin: admin / admin123")
    print()
    print("=== Email Setup (environment variables) ===")
    print("  export MAIL_USERNAME=yourapp@gmail.com")
    print("  export MAIL_PASSWORD=your_gmail_app_password")
    print("  export ADMIN_EMAIL=youradmin@gmail.com")
    app.run(debug=True, port=5000)
