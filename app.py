import sqlite3
from datetime import datetime
from functools import wraps
from flask import (
    Flask,
    flash,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)

app = Flask(__name__)
app.secret_key = "samsung-oneui-service-portal-secret-key"

DB_FILE = "samsung_modern_service.db"

ADMIN_CREDENTIALS = {"admin": "admin123"}

PRODUCT_CATEGORIES = [
    "Smartphone (Galaxy S / Z / A Series)",
    "Smart TV (Neo QLED / OLED / Crystal UHD)",
    "Refrigerator (Bespoke / Side-by-Side)",
    "Washing Machine (EcoBubble / AI Wash)",
    "Laptop (Galaxy Book)",
    "Wearables & Audio (Galaxy Watch / Buds)",
    "Air Conditioner (WindFree)",
]

DEFECT_TYPES = [
    "Display / Screen Issue",
    "Battery / Charging Defect",
    "Power / Not Turning On",
    "Cooling / Heating Malfunction",
    "Audio / Speaker / Mic Issue",
    "Software / Firmware Crash",
    "Physical / Hardware Noise",
    "Other",
]

STATUS_OPTIONS = ["Open", "In Progress", "Parts Ordered", "Resolved", "Closed"]
PRIORITY_OPTIONS = ["Normal", "High", "Urgent"]


# --- Database Helpers ---
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                mobile_number TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                email TEXT DEFAULT '',
                city TEXT DEFAULT '',
                registered_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_number TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL,
                mobile_number TEXT NOT NULL,
                product_category TEXT NOT NULL,
                model_name TEXT NOT NULL,
                serial_number TEXT DEFAULT '',
                defect_type TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'Normal',
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                admin_remarks TEXT DEFAULT '',
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (mobile_number) REFERENCES customers (mobile_number)
            )
            """
        )

        if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO customers (mobile_number, customer_name, email, city, registered_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    ("9876543210", "Arjun Kumar", "arjun.kumar@example.com", "Chennai", "2026-01-15 09:00:00"),
                    ("9123456780", "Priya Nair", "priya.nair@example.com", "Bengaluru", "2026-03-22 11:30:00"),
                    ("9988776655", "Rahul Sharma", "rahul.sharma@example.com", "Hyderabad", "2026-06-10 15:45:00"),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO incidents (
                    incident_number, customer_name, mobile_number, product_category,
                    model_name, serial_number, defect_type, priority, description,
                    status, admin_remarks, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        "SAM-2026-1001", "Arjun Kumar", "9876543210",
                        "Smartphone (Galaxy S / Z / A Series)", "Galaxy S25 Ultra",
                        "IMEI358912045678901", "Display / Screen Issue", "High",
                        "Vertical green line appeared on AMOLED display after security update.",
                        "In Progress", "Free display panel replacement approved under Samsung Care+.",
                        "Customer", "2026-12-10 10:15:00",
                    ),
                    (
                        "SAM-2026-1002", "Arjun Kumar", "9876543210",
                        "Wearables & Audio (Galaxy Watch / Buds)", "Galaxy Buds3 Pro",
                        "SN-GB3P-99210", "Battery / Charging Defect", "Normal",
                        "Left earbud battery drops from 100% to 10% within 20 minutes of playback.",
                        "Open", "", "Customer", "2026-12-13 16:40:00",
                    ),
                    (
                        "SAM-2026-1003", "Priya Nair", "9123456780",
                        "Smart TV (Neo QLED / OLED / Crystal UHD)", "65-inch Neo QLED QN90D",
                        "SN-TV65-44821", "Power / Not Turning On", "Urgent",
                        "Red standby LED blinks twice and TV fails to power on.",
                        "Parts Ordered", "SMPS power board dispatched from Chennai regional warehouse.",
                        "Admin", "2026-12-11 09:30:00",
                    ),
                    (
                        "SAM-2026-1004", "Rahul Sharma", "9988776655",
                        "Refrigerator (Bespoke / Side-by-Side)", "Bespoke AI 653L",
                        "SN-RF653-77412", "Cooling / Heating Malfunction", "High",
                        "Freezer compartment not holding temperature below 5°C.",
                        "Resolved", "Thermostat sensor replaced; cooling verified at -18°C.",
                        "Customer", "2026-12-08 14:20:00",
                    ),
                ],
            )
        conn.commit()


def generate_incident_number() -> str:
    year = datetime.now().year
    with get_db() as conn:
        max_id = conn.execute("SELECT MAX(id) FROM incidents").fetchone()[0] or 0
    return f"SAM-{year}-{1001 + max_id}"


def upsert_customer(mobile: str, name: str, email: str = "", city: str = ""):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT mobile_number FROM customers WHERE mobile_number = ?", (mobile,)
        ).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO customers (mobile_number, customer_name, email, city, registered_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (mobile, name, email, city, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
            conn.commit()


def status_badge_class(status: str) -> str:
    return {
        "Open": "bg-sky-50 text-sky-700 ring-1 ring-sky-200",
        "In Progress": "bg-amber-50 text-amber-700 ring-1 ring-amber-200",
        "Parts Ordered": "bg-violet-50 text-violet-700 ring-1 ring-violet-200",
        "Resolved": "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
        "Closed": "bg-slate-100 text-slate-600 ring-1 ring-slate-200",
    }.get(status, "bg-slate-100 text-slate-700")


def priority_badge_class(priority: str) -> str:
    return {
        "Urgent": "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
        "High": "bg-orange-50 text-orange-700 ring-1 ring-orange-200",
        "Normal": "bg-slate-100 text-slate-600 ring-1 ring-slate-200",
    }.get(priority, "bg-slate-100 text-slate-600")


def status_step_index(status: str) -> int:
    try:
        return STATUS_OPTIONS.index(status)
    except ValueError:
        return 0


app.jinja_env.globals.update(
    status_badge_class=status_badge_class,
    priority_badge_class=priority_badge_class,
    status_step_index=status_step_index,
    STATUS_OPTIONS=STATUS_OPTIONS,
)


# --- Auth Decorator ---
def login_required(role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if session.get("role") != role:
                flash("Please sign in to access this page.", "warning")
                return redirect(url_for("login"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# --- Base HTML Layout (Tailwind CSS v4 + Lucide Icons) ---
BASE_LAYOUT = """
<!doctype html>
<html lang="en" class="h-full bg-[#F5F7FA]">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }} · Samsung Care Portal</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
  <script src="https://unpkg.com/lucide@latest"></script>
  <style type="text/tailwindcss">
    @theme {
      --font-sans: "Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif;
      --color-samsung: #1428A0;
      --color-samsung-bright: #0381FE;
      --color-samsung-dark: #0B1659;
    }
  </style>
</head>
<body class="h-full font-sans text-slate-800 antialiased">

{% if session.get('role') %}
<div class="min-h-full flex flex-col lg:flex-row">
  <!-- Sidebar -->
  <aside class="w-full lg:w-72 bg-white border-b lg:border-b-0 lg:border-r border-slate-200/80 flex flex-col justify-between shrink-0">
    <div>
      <div class="px-6 py-6 flex items-center gap-3 border-b border-slate-100">
        <div class="w-10 h-10 rounded-2xl bg-gradient-to-br from-samsung to-samsung-bright text-white flex items-center justify-center shadow-md shadow-blue-900/15">
          <i data-lucide="shield-check" class="w-5 h-5"></i>
        </div>
        <div>
          <div class="text-sm font-extrabold tracking-tight text-slate-900">SAMSUNG <span class="text-samsung-bright">CARE</span></div>
          <div class="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
            {{ 'Admin Console' if session.get('role') == 'admin' else 'Customer Portal' }}
          </div>
        </div>
      </div>

      <nav class="p-4 space-y-1.5">
        {% if session.get('role') == 'customer' %}
          {% set nav_items = [
            ('customer_dashboard', 'layout-dashboard', 'My Requests'),
            ('customer_raise', 'plus-circle', 'Raise Incident'),
            ('customer_search', 'search', 'Track Incident')
          ] %}
        {% else %}
          {% set nav_items = [
            ('admin_dashboard', 'layers', 'All Service Requests'),
            ('admin_raise', 'file-plus-2', 'Raise for Customer'),
            ('admin_search', 'search', 'Search Incidents'),
            ('admin_customer_details', 'user-search', 'Customer 360° Lookup')
          ] %}
        {% endif %}

        {% for endpoint, icon, label in nav_items %}
          {% set active = (request.endpoint == endpoint) %}
          <a href="{{ url_for(endpoint) }}"
             class="flex items-center gap-3 px-4 py-3 rounded-2xl text-sm font-semibold transition-all
                    {{ 'bg-samsung text-white shadow-md shadow-blue-900/15' if active else 'text-slate-600 hover:bg-slate-100 hover:text-slate-900' }}">
            <i data-lucide="{{ icon }}" class="w-4 h-4"></i>
            <span>{{ label }}</span>
          </a>
        {% endfor %}
      </nav>
    </div>

    <div class="p-4 border-t border-slate-100">
      <div class="flex items-center gap-3 p-3 rounded-2xl bg-slate-50 border border-slate-200/60">
        <div class="w-9 h-9 rounded-xl bg-samsung/10 text-samsung font-bold text-sm flex items-center justify-center">
          {% if session.get('role') == 'customer' %}
            {{ session.get('customer_name', 'C')[0] | upper }}
          {% else %}
            AD
          {% endif %}
        </div>
        <div class="min-w-0 flex-1">
          <p class="text-xs font-bold text-slate-900 truncate">
            {{ session.get('customer_name') if session.get('role') == 'customer' else 'Service Admin' }}
          </p>
          <p class="text-[11px] text-slate-500 truncate">
            {{ session.get('mobile_number') if session.get('role') == 'customer' else '@' + session.get('admin_user', 'admin') }}
          </p>
        </div>
        <a href="{{ url_for('logout') }}" title="Sign out"
           class="p-2 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition">
          <i data-lucide="log-out" class="w-4 h-4"></i>
        </a>
      </div>
    </div>
  </aside>

  <!-- Main Content -->
  <main class="flex-1 min-w-0 p-6 lg:p-10">
    <div class="max-w-6xl mx-auto">
      {% with messages = get_flashed_messages(with_categories=true) %}
        {% for category, msg in messages %}
          {% set colors = {
            'success': 'bg-emerald-50 border-emerald-200 text-emerald-800',
            'danger': 'bg-rose-50 border-rose-200 text-rose-800',
            'warning': 'bg-amber-50 border-amber-200 text-amber-800',
            'info': 'bg-sky-50 border-sky-200 text-sky-800'
          } %}
          <div class="mb-6 flex items-center justify-between gap-3 px-4 py-3.5 rounded-2xl border text-sm font-medium {{ colors.get(category, colors['info']) }}">
            <span>{{ msg }}</span>
            <button onclick="this.parentElement.remove()" class="opacity-60 hover:opacity-100">
              <i data-lucide="x" class="w-4 h-4"></i>
            </button>
          </div>
        {% endfor %}
      {% endwith %}

      {{ body | safe }}
    </div>
  </main>
</div>
{% else %}
  {{ body | safe }}
{% endif %}

<script>
  lucide.createIcons();
</script>
</body>
</html>
"""


def render_page(title, body_html, **context):
    rendered_body = render_template_string(body_html, **context)
    return render_template_string(BASE_LAYOUT, title=title, body=rendered_body)


# --- Routes: Auth ---
@app.route("/")
def home():
    if session.get("role") == "customer":
        return redirect(url_for("customer_dashboard"))
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    active_tab = "customer"
    if request.method == "POST":
        login_type = request.form.get("login_type")
        active_tab = login_type or "customer"

        if login_type == "customer":
            mobile = request.form.get("mobile", "").strip()
            password = request.form.get("password", "").strip()

            if not (mobile.isdigit() and len(mobile) == 10):
                flash("Please enter a valid 10-digit mobile number.", "danger")
            elif mobile != password:
                flash("Password must match your 10-digit mobile number.", "danger")
            else:
                with get_db() as conn:
                    cust = conn.execute(
                        "SELECT * FROM customers WHERE mobile_number = ?", (mobile,)
                    ).fetchone()
                if not cust:
                    cust_name = f"Customer {mobile[-4:]}"
                    upsert_customer(mobile, cust_name)
                else:
                    cust_name = cust["customer_name"]

                session.clear()
                session["role"] = "customer"
                session["mobile_number"] = mobile
                session["customer_name"] = cust_name
                flash(f"Welcome back, {cust_name}!", "success")
                return redirect(url_for("customer_dashboard"))

        elif login_type == "admin":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "").strip()
            if ADMIN_CREDENTIALS.get(username) == password:
                session.clear()
                session["role"] = "admin"
                session["admin_user"] = username
                flash("Signed in to Samsung Service Admin Console.", "success")
                return redirect(url_for("admin_dashboard"))
            else:
                flash("Invalid admin username or password.", "danger")

    body = """
    <div class="min-h-screen grid lg:grid-cols-2">
      <!-- Left Brand Hero -->
      <div class="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-samsung-dark via-samsung to-samsung-bright text-white relative overflow-hidden">
        <div class="absolute -top-24 -right-24 w-96 h-96 bg-white/10 rounded-full blur-3xl"></div>
        <div class="absolute -bottom-24 -left-24 w-96 h-96 bg-sky-400/20 rounded-full blur-3xl"></div>

        <div class="relative z-10 flex items-center gap-3">
          <div class="w-11 h-11 rounded-2xl bg-white/15 backdrop-blur flex items-center justify-center">
            <i data-lucide="shield-check" class="w-6 h-6"></i>
          </div>
          <span class="text-lg font-extrabold tracking-tight">SAMSUNG CARE+</span>
        </div>

        <div class="relative z-10 max-w-md space-y-5">
          <span class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 text-xs font-semibold backdrop-blur">
            <i data-lucide="sparkles" class="w-3.5 h-3.5"></i> Product Defect & Repair Portal
          </span>
          <h1 class="text-4xl font-extrabold leading-tight tracking-tight">
            Fast, transparent service for every Galaxy & Home device.
          </h1>
          <p class="text-blue-100 text-sm leading-relaxed">
            Log hardware defects in seconds, track live technician updates, and manage customer repair history from one unified workspace.
          </p>
        </div>

        <div class="relative z-10 grid grid-cols-3 gap-4 pt-6 border-t border-white/15 text-xs">
          <div><div class="text-xl font-extrabold">24/7</div><div class="text-blue-200">Ticket Logging</div></div>
          <div><div class="text-xl font-extrabold">100%</div><div class="text-blue-200">Isolated Views</div></div>
          <div><div class="text-xl font-extrabold">Live</div><div class="text-blue-200">Status Stepper</div></div>
        </div>
      </div>

      <!-- Right Login Card -->
      <div class="flex items-center justify-center p-6 sm:p-12 bg-[#F5F7FA]">
        <div class="w-full max-w-md">
          <div class="bg-white rounded-3xl shadow-xl shadow-slate-200/70 border border-slate-200/70 p-8">
            <div class="mb-6">
              <h2 class="text-2xl font-extrabold text-slate-900">Sign in to Portal</h2>
              <p class="text-sm text-slate-500 mt-1">Select your role to continue.</p>
            </div>

            {% with messages = get_flashed_messages(with_categories=true) %}
              {% for category, msg in messages %}
                <div class="mb-5 px-4 py-3 rounded-2xl text-xs font-semibold
                  {{ 'bg-rose-50 text-rose-700 border border-rose-200' if category == 'danger' else 'bg-sky-50 text-sky-700 border border-sky-200' }}">
                  {{ msg }}
                </div>
              {% endfor %}
            {% endwith %}

            <!-- Segmented Switcher -->
            <div class="grid grid-cols-2 p-1.5 bg-slate-100 rounded-2xl mb-6">
              <button type="button" id="tab-customer" onclick="switchTab('customer')"
                class="py-2.5 text-xs font-bold rounded-xl transition-all">Customer Login</button>
              <button type="button" id="tab-admin" onclick="switchTab('admin')"
                class="py-2.5 text-xs font-bold rounded-xl transition-all">Admin Console</button>
            </div>

            <!-- Customer Form -->
            <form method="post" id="form-customer" class="space-y-4">
              <input type="hidden" name="login_type" value="customer">
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Mobile Number (Login ID)</label>
                <input type="text" id="cust-mobile" name="mobile" maxlength="10" required placeholder="e.g. 9876543210"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus
