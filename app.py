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
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30 focus:border-samsung-bright">
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Password (Same Mobile Number)</label>
                <input type="password" id="cust-pass" name="password" maxlength="10" required placeholder="Re-enter mobile number"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30 focus:border-samsung-bright">
              </div>
              <button type="submit"
                class="w-full py-3.5 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-lg shadow-blue-900/20 transition">
                Sign in as Customer
              </button>

              <div class="pt-4 border-t border-slate-100">
                <p class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-2">Quick Demo Fill</p>
                <div class="flex flex-wrap gap-2">
                  <button type="button" onclick="fillCustomer('9876543210')" class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-blue-50 hover:text-samsung text-xs font-semibold text-slate-600 transition">Arjun (9876543210)</button>
                  <button type="button" onclick="fillCustomer('9123456780')" class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-blue-50 hover:text-samsung text-xs font-semibold text-slate-600 transition">Priya (9123456780)</button>
                  <button type="button" onclick="fillCustomer('9988776655')" class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-blue-50 hover:text-samsung text-xs font-semibold text-slate-600 transition">Rahul (9988776655)</button>
                </div>
              </div>
            </form>

            <!-- Admin Form -->
            <form method="post" id="form-admin" class="space-y-4 hidden">
              <input type="hidden" name="login_type" value="admin">
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Admin Username</label>
                <input type="text" id="admin-user" name="username" required placeholder="admin"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30 focus:border-samsung-bright">
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Password</label>
                <input type="password" id="admin-pass" name="password" required placeholder="••••••••"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30 focus:border-samsung-bright">
              </div>
              <button type="submit"
                class="w-full py-3.5 rounded-2xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-bold shadow-lg shadow-slate-900/20 transition">
                Sign in to Admin Console
              </button>
              <div class="pt-4 border-t border-slate-100">
                <button type="button" onclick="fillAdmin()" class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700 transition">
                  Auto-fill Admin (admin / admin123)
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>

    <script>
      function switchTab(tab) {
        const isCust = tab === 'customer';
        document.getElementById('form-customer').classList.toggle('hidden', !isCust);
        document.getElementById('form-admin').classList.toggle('hidden', isCust);
        document.getElementById('tab-customer').className = isCust
          ? 'py-2.5 text-xs font-bold rounded-xl bg-white text-samsung shadow-sm transition-all'
          : 'py-2.5 text-xs font-bold rounded-xl text-slate-500 hover:text-slate-700 transition-all';
        document.getElementById('tab-admin').className = !isCust
          ? 'py-2.5 text-xs font-bold rounded-xl bg-white text-slate-900 shadow-sm transition-all'
          : 'py-2.5 text-xs font-bold rounded-xl text-slate-500 hover:text-slate-700 transition-all';
      }
      function fillCustomer(num) {
        document.getElementById('cust-mobile').value = num;
        document.getElementById('cust-pass').value = num;
      }
      function fillAdmin() {
        document.getElementById('admin-user').value = 'admin';
        document.getElementById('admin-pass').value = 'admin123';
      }
      switchTab('{{ active_tab }}');
    </script>
    """
    return render_page("Sign In", body, active_tab=active_tab)


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("login"))


# --- Routes: Customer Portal ---
@app.route("/customer")
@login_required("customer")
def customer_dashboard():
    mobile = session["mobile_number"]
    with get_db() as conn:
        incidents = conn.execute(
            "SELECT * FROM incidents WHERE mobile_number = ? ORDER BY id DESC", (mobile,)
        ).fetchall()

    total = len(incidents)
    active_count = sum(1 for r in incidents if r["status"] in ("Open", "In Progress", "Parts Ordered"))
    resolved_count = sum(1 for r in incidents if r["status"] in ("Resolved", "Closed"))

    body = """
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
      <div>
        <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">My Service Requests</h1>
        <p class="text-sm text-slate-500 mt-1">Showing incidents registered under <span class="font-semibold text-slate-700">{{ mobile }}</span></p>
      </div>
      <a href="{{ url_for('customer_raise') }}"
         class="inline-flex items-center gap-2 px-5 py-3 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-md shadow-blue-900/15 transition">
        <i data-lucide="plus" class="w-4 h-4"></i> Raise New Incident
      </a>
    </div>

    <!-- KPI Cards -->
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm flex items-center gap-4">
        <div class="w-12 h-12 rounded-2xl bg-blue-50 text-samsung flex items-center justify-center"><i data-lucide="ticket" class="w-6 h-6"></i></div>
        <div><div class="text-xs font-semibold text-slate-500">Total Requests</div><div class="text-2xl font-extrabold text-slate-900">{{ total }}</div></div>
      </div>
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm flex items-center gap-4">
        <div class="w-12 h-12 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center"><i data-lucide="wrench" class="w-6 h-6"></i></div>
        <div><div class="text-xs font-semibold text-slate-500">Active Repairs</div><div class="text-2xl font-extrabold text-slate-900">{{ active_count }}</div></div>
      </div>
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm flex items-center gap-4">
        <div class="w-12 h-12 rounded-2xl bg-emerald-50 text-emerald-600 flex items-center justify-center"><i data-lucide="check-circle-2" class="w-6 h-6"></i></div>
        <div><div class="text-xs font-semibold text-slate-500">Resolved / Closed</div><div class="text-2xl font-extrabold text-slate-900">{{ resolved_count }}</div></div>
      </div>
    </div>

    {% if not incidents %}
      <div class="bg-white rounded-3xl border border-slate-200/70 p-12 text-center">
        <div class="w-14 h-14 mx-auto rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mb-4">
          <i data-lucide="inbox" class="w-7 h-7"></i>
        </div>
        <h3 class="text-base font-bold text-slate-900">No service requests yet</h3>
        <p class="text-sm text-slate-500 mt-1 mb-5">Need help with a Samsung device? Log a defect report in under a minute.</p>
        <a href="{{ url_for('customer_raise') }}" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-2xl bg-samsung text-white text-sm font-bold">Raise Incident</a>
      </div>
    {% else %}
      <div class="space-y-5">
        {% for row in incidents %}
          {% set current_step = status_step_index(row.status) %}
          <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 hover:shadow-md transition">
            <div class="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-slate-100">
              <div>
                <div class="flex items-center gap-2.5">
                  <span class="text-base font-extrabold text-slate-900">{{ row.incident_number }}</span>
                  <span class="px-2.5 py-0.5 rounded-full text-xs font-bold {{ status_badge_class(row.status) }}">{{ row.status }}</span>
                  <span class="px-2.5 py-0.5 rounded-full text-xs font-semibold {{ priority_badge_class(row.priority) }}">{{ row.priority }}</span>
                </div>
                <p class="text-sm font-semibold text-slate-700 mt-1">{{ row.model_name }} <span class="text-slate-400 font-normal">· {{ row.product_category }}</span></p>
              </div>
              <div class="text-right text-xs text-slate-500">
                <div>Created {{ row.created_at }}</div>
                <div class="mt-0.5">Serial/IMEI: <span class="font-mono text-slate-700">{{ row.serial_number or 'N/A' }}</span></div>
              </div>
            </div>

            <div class="py-4">
              <div class="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1">{{ row.defect_type }}</div>
              <p class="text-sm text-slate-700 leading-relaxed">{{ row.description }}</p>
              {% if row.admin_remarks %}
                <div class="mt-3 p-3.5 rounded-2xl bg-emerald-50/70 border border-emerald-200/70 flex items-start gap-2.5 text-xs text-emerald-900">
                  <i data-lucide="message-square-check" class="w-4 h-4 text-emerald-600 shrink-0 mt-0.5"></i>
                  <div><span class="font-bold">Technician Update:</span> {{ row.admin_remarks }}</div>
                </div>
              {% endif %}
            </div>

            <!-- Repair Progress Stepper -->
            <div class="pt-4 border-t border-slate-100">
              <div class="grid grid-cols-5 gap-2">
                {% for st in STATUS_OPTIONS %}
                  {% set done = loop.index0 <= current_step %}
                  <div>
                    <div class="h-1.5 rounded-full {{ 'bg-samsung-bright' if done else 'bg-slate-200' }}"></div>
                    <div class="text-[11px] mt-1.5 font-semibold truncate {{ 'text-samsung' if done else 'text-slate-400' }}">{{ st }}</div>
                  </div>
                {% endfor %}
              </div>
            </div>
          </div>
        {% endfor %}
      </div>
    {% endif %}
    """
    return render_page(
        "My Requests", body, incidents=incidents, mobile=mobile,
        total=total, active_count=active_count, resolved_count=resolved_count,
    )


@app.route("/customer/raise", methods=["GET", "POST"])
@login_required("customer")
def customer_raise():
    mobile = session["mobile_number"]
    name = session["customer_name"]

    if request.method == "POST":
        product_category = request.form.get("product_category")
        model_name = request.form.get("model_name", "").strip()
        serial_number = request.form.get("serial_number", "").strip()
        defect_type = request.form.get("defect_type")
        priority = request.form.get("priority", "Normal")
        description = request.form.get("description", "").strip()

        if not model_name or not description:
            flash("Model Name and Defect Description are required.", "danger")
        else:
            inc_num = generate_incident_number()
            with get_db() as conn:
                conn.execute(
                    """
                    INSERT INTO incidents (
                        incident_number, customer_name, mobile_number, product_category,
                        model_name, serial_number, defect_type, priority, description,
                        status, created_by, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', 'Customer', ?)
                    """,
                    (
                        inc_num, name, mobile, product_category, model_name,
                        serial_number, defect_type, priority, description,
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                conn.commit()
            flash(f"Service request created! Your Incident Number is {inc_num}.", "success")
            return redirect(url_for("customer_dashboard"))

    body = """
    <div class="mb-6">
      <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">Raise Product Defect Request</h1>
      <p class="text-sm text-slate-500 mt-1">Incidents are automatically linked to your registered mobile number.</p>
    </div>

    <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 sm:p-8">
      <form method="post" class="space-y-6">
        <div class="grid sm:grid-cols-2 gap-5">
          <div>
            <label class="block text-xs font-bold text-slate-500 mb-1.5">Customer Name</label>
            <input type="text" value="{{ name }}" disabled class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-100 text-slate-500 text-sm cursor-not-allowed">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-500 mb-1.5">Registered Mobile (Locked)</label>
            <input type="text" value="{{ mobile }}" disabled class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-100 text-slate-500 text-sm cursor-not-allowed">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Product Category</label>
            <select name="product_category" class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
              {% for cat in categories %}<option>{{ cat }}</option>{% endfor %}
            </select>
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Model Name *</label>
            <input type="text" name="model_name" required placeholder="e.g. Galaxy S25 Ultra / QN90D TV"
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Serial / IMEI Number (Optional)</label>
            <input type="text" name="serial_number" placeholder="e.g. IMEI3589..."
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">Defect Type</label>
              <select name="defect_type" class="w-full px-3 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
                {% for d in defects %}<option>{{ d }}</option>{% endfor %}
              </select>
            </div>
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">Priority</label>
              <select name="priority" class="w-full px-3 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
                {% for p in priorities %}<option>{{ p }}</option>{% endfor %}
              </select>
            </div>
          </div>
        </div>

        <div>
          <label class="block text-xs font-bold text-slate-700 mb-1.5">Defect Description *</label>
          <textarea name="description" rows="4" required placeholder="Describe when the issue started, symptoms, or error codes..."
            class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30"></textarea>
        </div>

        <div class="flex justify-end gap-3">
          <a href="{{ url_for('customer_dashboard') }}" class="px-5 py-3 rounded-2xl border border-slate-200 text-slate-600 text-sm font-bold hover:bg-slate-50">Cancel</a>
          <button type="submit" class="px-6 py-3 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-md shadow-blue-900/15 transition">
            Submit Service Request
          </button>
        </div>
      </form>
    </div>
    """
    return render_page(
        "Raise Incident", body, name=name, mobile=mobile,
        categories=PRODUCT_CATEGORIES, defects=DEFECT_TYPES, priorities=PRIORITY_OPTIONS,
    )


@app.route("/customer/search", methods=["GET", "POST"])
@login_required("customer")
def customer_search():
    mobile = session["mobile_number"]
    results = None
    query_val = ""
    search_by = "incident"

    if request.method == "POST":
        search_by = request.form.get("search_by", "incident")
        query_val = request.form.get("query_val", "").strip()
        with get_db() as conn:
            if search_by == "incident":
                results = conn.execute(
                    "SELECT * FROM incidents WHERE mobile_number = ? AND UPPER(incident_number) = UPPER(?)",
                    (mobile, query_val),
                ).fetchall()
            else:
                results = conn.execute(
                    "SELECT * FROM incidents WHERE mobile_number = ? ORDER BY id DESC",
                    (mobile,),
                ).fetchall()

    body = """
    <div class="mb-6">
      <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">Track Incident Details</h1>
      <p class="text-sm text-slate-500 mt-1">Look up your service requests by Incident Number or your registered mobile number.</p>
    </div>

    <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 mb-6">
      <form method="post" class="grid sm:grid-cols-12 gap-4 items-end">
        <div class="sm:col-span-4">
          <label class="block text-xs font-bold text-slate-700 mb-1.5">Search By</label>
          <select name="search_by" class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
            <option value="incident" {{ 'selected' if search_by == 'incident' else '' }}>Incident Number</option>
            <option value="mobile" {{ 'selected' if search_by == 'mobile' else '' }}>My Registered Mobile ({{ mobile }})</option>
          </select>
        </div>
        <div class="sm:col-span-5">
          <label class="block text-xs font-bold text-slate-700 mb-1.5">Incident Number</label>
          <input type="text" name="query_val" value="{{ query_val }}" placeholder="e.g. SAM-2026-1001"
            class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
        </div>
        <div class="sm:col-span-3">
          <button type="submit" class="w-full py-3 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-md shadow-blue-900/15">
            Get Details
          </button>
        </div>
      </form>
    </div>

    {% if results is not none %}
      {% if not results %}
        <div class="bg-amber-50 border border-amber-200 text-amber-800 rounded-2xl p-4 text-sm font-medium">
          No matching incidents found under your account ({{ mobile }}).
        </div>
      {% else %}
        <div class="space-y-4">
          {% for row in results %}
            <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6">
              <div class="flex flex-wrap justify-between items-center gap-2 mb-3">
                <div class="flex items-center gap-2.5">
                  <span class="text-base font-extrabold text-slate-900">{{ row.incident_number }}</span>
                  <span class="px-2.5 py-0.5 rounded-full text-xs font-bold {{ status_badge_class(row.status) }}">{{ row.status }}</span>
                </div>
                <span class="text-xs text-slate-500">{{ row.created_at }}</span>
              </div>
              <p class="text-sm font-semibold text-slate-800">{{ row.model_name }} · {{ row.product_category }}</p>
              <p class="text-sm text-slate-600 mt-1">{{ row.description }}</p>
              {% if row.admin_remarks %}
                <div class="mt-3 p-3 rounded-2xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900">
                  <strong>Service Center Remarks:</strong> {{ row.admin_remarks }}
                </div>
              {% endif %}
            </div>
          {% endfor %}
        </div>
      {% endif %}
    {% endif %}
    """
    return render_page("Track Incident", body, results=results, mobile=mobile, query_val=query_val, search_by=search_by)


# --- Routes: Admin Portal ---
@app.route("/admin", methods=["GET", "POST"])
@login_required("admin")
def admin_dashboard():
    if request.method == "POST":
        inc_num = request.form.get("incident_number")
        new_status = request.form.get("status")
        new_priority = request.form.get("priority", "Normal")
        remarks = request.form.get("admin_remarks", "").strip()
        with get_db() as conn:
            conn.execute(
                "UPDATE incidents SET status = ?, priority = ?, admin_remarks = ? WHERE incident_number = ?",
                (new_status, new_priority, remarks, inc_num),
            )
            conn.commit()
        flash(f"Updated {inc_num} → {new_status}.", "success")
        return redirect(url_for("admin_dashboard", status=request.args.get("status", "All")))

    status_filter = request.args.get("status", "All")
    with get_db() as conn:
        all_rows = conn.execute("SELECT * FROM incidents ORDER BY id DESC").fetchall()
        if status_filter != "All":
            incidents = [r for r in all_rows if r["status"] == status_filter]
        else:
            incidents = all_rows

    kpis = {
        "total": len(all_rows),
        "open": sum(1 for r in all_rows if r["status"] == "Open"),
        "active": sum(1 for r in all_rows if r["status"] in ("In Progress", "Parts Ordered")),
        "resolved": sum(1 for r in all_rows if r["status"] in ("Resolved", "Closed")),
    }

    body = """
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
      <div>
        <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">Service Operations Console</h1>
        <p class="text-sm text-slate-500 mt-1">Manage all customer defect requests and technician updates.</p>
      </div>
      <a href="{{ url_for('admin_raise') }}"
         class="inline-flex items-center gap-2 px-5 py-3 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-md shadow-blue-900/15 transition">
        <i data-lucide="plus" class="w-4 h-4"></i> Raise Incident
      </a>
    </div>

    <!-- KPI Grid -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm">
        <div class="text-xs font-semibold text-slate-500">Total Tickets</div>
        <div class="text-3xl font-extrabold text-slate-900 mt-1">{{ kpis.total }}</div>
      </div>
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm">
        <div class="text-xs font-semibold text-sky-600">Open</div>
        <div class="text-3xl font-extrabold text-slate-900 mt-1">{{ kpis.open }}</div>
      </div>
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm">
        <div class="text-xs font-semibold text-amber-600">In Progress / Parts</div>
        <div class="text-3xl font-extrabold text-slate-900 mt-1">{{ kpis.active }}</div>
      </div>
      <div class="bg-white p-5 rounded-3xl border border-slate-200/70 shadow-sm">
        <div class="text-xs font-semibold text-emerald-600">Resolved / Closed</div>
        <div class="text-3xl font-extrabold text-slate-900 mt-1">{{ kpis.resolved }}</div>
      </div>
    </div>

    <!-- Filter Pills -->
    <div class="flex flex-wrap gap-2 mb-5">
      {% for st in ['All'] + statuses %}
        <a href="{{ url_for('admin_dashboard', status=st) }}"
           class="px-4 py-2 rounded-2xl text-xs font-bold transition
                  {{ 'bg-slate-900 text-white shadow-sm' if status_filter == st else 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50' }}">
          {{ st }}
        </a>
      {% endfor %}
    </div>

    <!-- Incidents Table -->
    <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-slate-50/80 border-b border-slate-200/70 text-[11px] font-bold uppercase tracking-wider text-slate-500">
              <th class="py-3.5 px-5">Incident</th>
              <th class="py-3.5 px-5">Customer</th>
              <th class="py-3.5 px-5">Device & Defect</th>
              <th class="py-3.5 px-5">Status</th>
              <th class="py-3.5 px-5 text-right">Action</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-sm">
            {% for row in incidents %}
            <tr class="hover:bg-slate-50/60 transition">
              <td class="py-4 px-5">
                <div class="font-extrabold text-slate-900">{{ row.incident_number }}</div>
                <div class="text-xs text-slate-400 mt-0.5">{{ row.created_at }} · {{ row.created_by }}</div>
              </td>
              <td class="py-4 px-5">
                <div class="font-semibold text-slate-800">{{ row.customer_name }}</div>
                <a href="{{ url_for('admin_customer_details', mobile=row.mobile_number) }}"
                   class="text-xs font-semibold text-samsung-bright hover:underline inline-flex items-center gap-1 mt-0.5">
                  {{ row.mobile_number }} <i data-lucide="arrow-up-right" class="w-3 h-3"></i>
                </a>
              </td>
              <td class="py-4 px-5">
                <div class="font-semibold text-slate-800">{{ row.model_name }}</div>
                <div class="text-xs text-slate-500">{{ row.defect_type }}</div>
              </td>
              <td class="py-4 px-5">
                <span class="px-2.5 py-1 rounded-full text-xs font-bold {{ status_badge_class(row.status) }}">{{ row.status }}</span>
                <span class="ml-1 px-2 py-0.5 rounded-full text-[11px] font-semibold {{ priority_badge_class(row.priority) }}">{{ row.priority }}</span>
              </td>
              <td class="py-4 px-5 text-right">
                <button type="button"
                  data-inc="{{ row.incident_number }}"
                  data-status="{{ row.status }}"
                  data-priority="{{ row.priority }}"
                  data-remarks="{{ row.admin_remarks }}"
                  data-desc="{{ row.description }}"
                  onclick="openEditModal(this)"
                  class="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-samsung hover:text-white text-xs font-bold text-slate-700 transition">
                  Manage
                </button>
              </td>
            </tr>
            {% else %}
            <tr><td colspan="5" class="py-10 text-center text-sm text-slate-400">No service requests match this filter.</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <!-- Edit Modal -->
    <div id="editModal" class="fixed inset-0 z-50 hidden items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
      <div class="bg-white w-full max-w-lg rounded-3xl shadow-2xl border border-slate-200 p-6">
        <div class="flex items-center justify-between pb-4 border-b border-slate-100">
          <div>
            <h3 class="text-lg font-extrabold text-slate-900">Manage <span id="m-inc-label"></span></h3>
            <p id="m-desc" class="text-xs text-slate-500 mt-1"></p>
          </div>
          <button onclick="closeEditModal()" class="p-2 rounded-xl text-slate-400 hover:bg-slate-100"><i data-lucide="x" class="w-4 h-4"></i></button>
        </div>
        <form method="post" class="space-y-4 mt-5">
          <input type="hidden" name="incident_number" id="m-inc-input">
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">Status</label>
              <select name="status" id="m-status" class="w-full px-3.5 py-2.5 rounded-2xl border border-slate-200 bg-slate-50 text-sm">
                {% for st in statuses %}<option value="{{ st }}">{{ st }}</option>{% endfor %}
              </select>
            </div>
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">Priority</label>
              <select name="priority" id="m-priority" class="w-full px-3.5 py-2.5 rounded-2xl border border-slate-200 bg-slate-50 text-sm">
                {% for p in priorities %}<option value="{{ p }}">{{ p }}</option>{% endfor %}
              </select>
            </div>
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Technician / Admin Remarks</label>
            <textarea name="admin_remarks" id="m-remarks" rows="3" placeholder="Add diagnosis, warranty status, or ETA..."
              class="w-full px-3.5 py-2.5 rounded-2xl border border-slate-200 bg-slate-50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30"></textarea>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeEditModal()" class="px-4 py-2.5 rounded-2xl border border-slate-200 text-xs font-bold text-slate-600">Cancel</button>
            <button type="submit" class="px-5 py-2.5 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-xs font-bold shadow-md">Save Changes</button>
          </div>
        </form>
      </div>
    </div>

    <script>
      function openEditModal(btn) {
        document.getElementById('m-inc-label').textContent = btn.dataset.inc;
        document.getElementById('m-inc-input').value = btn.dataset.inc;
        document.getElementById('m-status').value = btn.dataset.status;
        document.getElementById('m-priority').value = btn.dataset.priority;
        document.getElementById('m-remarks').value = btn.dataset.remarks;
        document.getElementById('m-desc').textContent = btn.dataset.desc;
        const m = document.getElementById('editModal');
        m.classList.remove('hidden');
        m.classList.add('flex');
      }
      function closeEditModal() {
        const m = document.getElementById('editModal');
        m.classList.add('hidden');
        m.classList.remove('flex');
      }
    </script>
    """
    return render_page(
        "Admin Console", body, incidents=incidents, kpis=kpis,
        statuses=STATUS_OPTIONS, priorities=PRIORITY_OPTIONS, status_filter=status_filter,
    )


@app.route("/admin/raise", methods=["GET", "POST"])
@login_required("admin")
def admin_raise():
    prefill_mobile = request.args.get("mobile", "").strip()
    prefill_customer = None
    if prefill_mobile:
        with get_db() as conn:
            prefill_customer = conn.execute(
                "SELECT * FROM customers WHERE mobile_number = ?", (prefill_mobile,)
            ).fetchone()

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        mobile = request.form.get("mobile_number", "").strip()
        email = request.form.get("email", "").strip()
        city = request.form.get("city", "").strip()
        product_category = request.form.get("product_category")
        model_name = request.form.get("model_name", "").strip()
        serial_number = request.form.get("serial_number", "").strip()
        defect_type = request.form.get("defect_type")
        priority = request.form.get("priority", "Normal")
        description = request.form.get("description", "").strip()

        if not (mobile.isdigit() and len(mobile) == 10):
            flash("Enter a valid 10-digit customer mobile number.", "danger")
        elif not customer_name or not model_name or not description:
            flash("Customer Name, Model Name, and Defect Description are required.", "danger")
        else:
            upsert_customer(mobile, customer_name, email, city)
            inc_num = generate_incident_number()
            with get_db() as conn:
                conn.execute(
                    """
                    INSERT INTO incidents (
                        incident_number, customer_name, mobile_number, product_category,
                        model_name, serial_number, defect_type, priority, description,
                        status, created_by, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', 'Admin', ?)
                    """,
                    (
                        inc_num, customer_name, mobile, product_category, model_name,
                        serial_number, defect_type, priority, description,
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                conn.commit()
            flash(f"Created incident {inc_num} for {customer_name} ({mobile}).", "success")
            return redirect(url_for("admin_dashboard"))

    body = """
    <div class="mb-6">
      <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">Raise Incident for Customer</h1>
      <p class="text-sm text-slate-500 mt-1">Log a service request on behalf of any existing or new customer.</p>
    </div>

    <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 sm:p-8">
      <form method="post" class="space-y-6">
        <div class="grid sm:grid-cols-2 gap-5">
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Customer Name *</label>
            <input type="text" name="customer_name" required value="{{ prefill_customer.customer_name if prefill_customer else '' }}"
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Customer Mobile (10 digits) *</label>
            <input type="text" name="mobile_number" maxlength="10" required value="{{ prefill_mobile }}"
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Email (Optional)</label>
            <input type="email" name="email" value="{{ prefill_customer.email if prefill_customer else '' }}"
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">City (Optional)</label>
            <input type="text" name="city" value="{{ prefill_customer.city if prefill_customer else '' }}"
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Product Category</label>
            <select name="product_category" class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
              {% for cat in categories %}<option>{{ cat }}</option>{% endfor %}
            </select>
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Model Name *</label>
            <input type="text" name="model_name" required placeholder="e.g. Galaxy Z Fold6"
              class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1.5">Serial / IMEI Number</label>
            <input type="text" name="serial_number" class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">Defect Type</label>
              <select name="defect_type" class="w-full px-3 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
                {% for d in defects %}<option>{{ d }}</option>{% endfor %}
              </select>
            </div>
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">Priority</label>
              <select name="priority" class="w-full px-3 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
                {% for p in priorities %}<option>{{ p }}</option>{% endfor %}
              </select>
            </div>
          </div>
        </div>
        <div>
          <label class="block text-xs font-bold text-slate-700 mb-1.5">Defect Description *</label>
          <textarea name="description" rows="4" required class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm"></textarea>
        </div>
        <div class="flex justify-end gap-3">
          <a href="{{ url_for('admin_dashboard') }}" class="px-5 py-3 rounded-2xl border border-slate-200 text-slate-600 text-sm font-bold">Cancel</a>
          <button type="submit" class="px-6 py-3 rounded-2xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-bold shadow-md">Create Incident</button>
        </div>
      </form>
    </div>
    """
    return render_page(
        "Admin Raise Incident", body, categories=PRODUCT_CATEGORIES,
        defects=DEFECT_TYPES, priorities=PRIORITY_OPTIONS,
        prefill_mobile=prefill_mobile, prefill_customer=prefill_customer,
    )


@app.route("/admin/search", methods=["GET", "POST"])
@login_required("admin")
def admin_search():
    results = None
    query_val = ""
    search_by = "incident"

    if request.method == "POST":
        search_by = request.form.get("search_by", "incident")
        query_val = request.form.get("query_val", "").strip()
        with get_db() as conn:
            if search_by == "incident":
                results = conn.execute(
                    "SELECT * FROM incidents WHERE UPPER(incident_number) = UPPER(?)", (query_val,)
                ).fetchall()
            else:
                results = conn.execute(
                    "SELECT * FROM incidents WHERE mobile_number = ? ORDER BY id DESC", (query_val,)
                ).fetchall()

    body = """
    <div class="mb-6">
      <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">Global Incident Search</h1>
      <p class="text-sm text-slate-500 mt-1">Search across all customer tickets using Incident Number or Mobile Number.</p>
    </div>

    <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 mb-6">
      <form method="post" class="grid sm:grid-cols-12 gap-4 items-end">
        <div class="sm:col-span-4">
          <label class="block text-xs font-bold text-slate-700 mb-1.5">Search By</label>
          <select name="search_by" class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
            <option value="incident" {{ 'selected' if search_by == 'incident' else '' }}>Incident Number</option>
            <option value="mobile" {{ 'selected' if search_by == 'mobile' else '' }}>Mobile Number</option>
          </select>
        </div>
        <div class="sm:col-span-5">
          <label class="block text-xs font-bold text-slate-700 mb-1.5">Search Query</label>
          <input type="text" name="query_val" value="{{ query_val }}" required placeholder="e.g. SAM-2026-1001 or 9876543210"
            class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm">
        </div>
        <div class="sm:col-span-3">
          <button type="submit" class="w-full py-3 rounded-2xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-bold">Search</button>
        </div>
      </form>
    </div>

    {% if results is not none %}
      {% if not results %}
        <div class="bg-amber-50 border border-amber-200 text-amber-800 rounded-2xl p-4 text-sm font-medium">No matching incidents found.</div>
      {% else %}
        <div class="space-y-4">
          {% for row in results %}
            <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6">
              <div class="flex flex-wrap justify-between items-center gap-2 mb-2">
                <div class="flex items-center gap-2.5">
                  <span class="text-base font-extrabold text-slate-900">{{ row.incident_number }}</span>
                  <span class="px-2.5 py-0.5 rounded-full text-xs font-bold {{ status_badge_class(row.status) }}">{{ row.status }}</span>
                </div>
                <a href="{{ url_for('admin_customer_details', mobile=row.mobile_number) }}" class="text-xs font-bold text-samsung-bright hover:underline">
                  {{ row.customer_name }} ({{ row.mobile_number }})
                </a>
              </div>
              <p class="text-sm font-semibold text-slate-800">{{ row.model_name }} · {{ row.defect_type }}</p>
              <p class="text-sm text-slate-600 mt-1">{{ row.description }}</p>
              {% if row.admin_remarks %}
                <div class="mt-3 p-3 rounded-2xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900">
                  <strong>Remarks:</strong> {{ row.admin_remarks }}
                </div>
              {% endif %}
            </div>
          {% endfor %}
        </div>
      {% endif %}
    {% endif %}
    """
    return render_page("Search Incidents", body, results=results, query_val=query_val, search_by=search_by)


# --- Admin: Add New Customer ---
@app.route("/admin/add-customer", methods=["POST"])
@login_required("admin")
def admin_add_customer():
    mobile = request.form.get("mobile_number", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    email = request.form.get("email", "").strip()
    city = request.form.get("city", "").strip()

    if not (mobile.isdigit() and len(mobile) == 10):
        flash("Please enter a valid 10-digit mobile number.", "danger")
        return redirect(url_for("admin_customer_details", mobile=mobile))

    if not customer_name:
        flash("Customer Name is required.", "danger")
        return redirect(url_for("admin_customer_details", mobile=mobile))

    with get_db() as conn:
        exists = conn.execute(
            "SELECT 1 FROM customers WHERE mobile_number = ?", (mobile,)
        ).fetchone()

    if exists:
        flash(f"Customer with mobile {mobile} already exists.", "warning")
    else:
        upsert_customer(mobile, customer_name, email, city)
        flash(f"Customer {customer_name} ({mobile}) added successfully.", "success")

    return redirect(url_for("admin_customer_details", mobile=mobile))


# --- Dedicated Admin Page: Customer 360° Lookup by Mobile Number ---
@app.route("/admin/customer-details", methods=["GET", "POST"])
@login_required("admin")
def admin_customer_details():
    mobile_query = (
        request.form.get("mobile_number", "").strip()
        if request.method == "POST"
        else request.args.get("mobile", "").strip()
    )
    customer = None
    incidents = []
    searched = bool(mobile_query)

    if mobile_query:
        with get_db() as conn:
            customer = conn.execute(
                "SELECT * FROM customers WHERE mobile_number = ?", (mobile_query,)
            ).fetchone()
            incidents = conn.execute(
                "SELECT * FROM incidents WHERE mobile_number = ? ORDER BY id DESC",
                (mobile_query,),
            ).fetchall()

    body = """
    <div class="mb-6">
      <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">Customer 360° Lookup</h1>
      <p class="text-sm text-slate-500 mt-1">Fetch complete customer profile details and service history using their mobile number.</p>
    </div>

    <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 mb-6">
      <form method="post" class="flex flex-col sm:flex-row gap-3">
        <div class="relative flex-1">
          <i data-lucide="smartphone" class="w-4 h-4 text-slate-400 absolute left-4 top-1/2 -translate-y-1/2"></i>
          <input type="text" name="mobile_number" maxlength="10" value="{{ mobile_query }}" required
            placeholder="Enter 10-digit customer mobile number (e.g. 9876543210)"
            class="w-full pl-11 pr-4 py-3.5 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
        </div>
        <button type="submit" class="px-6 py-3.5 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-md shadow-blue-900/15">
          Get Customer Details
        </button>
      </form>
    </div>

    {% if searched %}
      {% if not customer %}
        <div class="bg-amber-50 border border-amber-200 text-amber-900 rounded-3xl p-5 text-sm font-medium mb-6 flex items-center gap-3">
          <i data-lucide="user-plus" class="w-5 h-5 text-amber-600 shrink-0"></i>
          <span>No customer profile found for <strong>{{ mobile_query }}</strong>. Register them below:</span>
        </div>

        <!-- Inline Add Customer Form -->
        <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm p-6 sm:p-8">
          <h2 class="text-lg font-extrabold text-slate-900 mb-1">Add New Customer</h2>
          <p class="text-xs text-slate-500 mb-6">Once added, you can immediately view their 360° profile and raise service requests.</p>

          <form method="post" action="{{ url_for('admin_add_customer') }}" class="space-y-5">
            <div class="grid sm:grid-cols-2 gap-5">
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Mobile Number (10 digits) *</label>
                <input type="text" name="mobile_number" maxlength="10" value="{{ mobile_query }}" required
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Customer Full Name *</label>
                <input type="text" name="customer_name" required placeholder="e.g. Karthik Subramanian"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">Email (Optional)</label>
                <input type="email" name="email" placeholder="e.g. karthik@example.com"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">City (Optional)</label>
                <input type="text" name="city" placeholder="e.g. Chennai"
                  class="w-full px-4 py-3 rounded-2xl border border-slate-200 bg-slate-50/50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-samsung-bright/30">
              </div>
            </div>

            <div class="flex justify-end">
              <button type="submit"
                class="inline-flex items-center gap-2 px-6 py-3 rounded-2xl bg-samsung hover:bg-samsung-dark text-white text-sm font-bold shadow-md shadow-blue-900/15 transition">
                <i data-lucide="check" class="w-4 h-4"></i> Save &amp; Open Profile
              </button>
            </div>
          </form>
        </div>
      {% else %}
        <!-- Profile Card -->
        <div class="bg-gradient-to-br from-samsung-dark to-samsung text-white rounded-3xl p-6 sm:p-8 shadow-lg shadow-blue-900/15 mb-6">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-6">
            <div class="flex items-center gap-4">
              <div class="w-16 h-16 rounded-2xl bg-white/15 backdrop-blur flex items-center justify-center text-2xl font-extrabold">
                {{ customer.customer_name[0] | upper }}
              </div>
              <div>
                <h2 class="text-2xl font-extrabold">{{ customer.customer_name }}</h2>
                <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-blue-100 mt-1">
                  <span class="inline-flex items-center gap-1"><i data-lucide="phone" class="w-3.5 h-3.5"></i> {{ customer.mobile_number }}</span>
                  <span class="inline-flex items-center gap-1"><i data-lucide="mail" class="w-3.5 h-3.5"></i> {{ customer.email or 'Not provided' }}</span>
                  <span class="inline-flex items-center gap-1"><i data-lucide="map-pin" class="w-3.5 h-3.5"></i> {{ customer.city or 'Not provided' }}</span>
                </div>
              </div>
            </div>
            <a href="{{ url_for('admin_raise', mobile=customer.mobile_number) }}"
               class="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-2xl bg-white text-samsung hover:bg-blue-50 text-xs font-extrabold transition shrink-0">
              <i data-lucide="plus-circle" class="w-4 h-4"></i> Raise Incident for Customer
            </a>
          </div>

          <div class="grid grid-cols-3 gap-4 mt-6 pt-6 border-t border-white/15 text-xs">
            <div><div class="text-blue-200">Registered On</div><div class="font-bold text-sm mt-0.5">{{ customer.registered_at }}</div></div>
            <div><div class="text-blue-200">Total Requests</div><div class="font-bold text-sm mt-0.5">{{ incidents | length }}</div></div>
            <div>
              <div class="text-blue-200">Active Tickets</div>
              <div class="font-bold text-sm mt-0.5">
                {{ incidents | selectattr('status', 'in', ['Open', 'In Progress', 'Parts Ordered']) | list | length }}
              </div>
            </div>
          </div>
        </div>

        <!-- Customer's Incident History -->
        <h3 class="text-base font-extrabold text-slate-900 mb-3">Service Request History</h3>
        {% if not incidents %}
          <div class="bg-white rounded-3xl border border-slate-200/70 p-8 text-center text-sm text-slate-500">
            This customer has no service requests yet.
          </div>
        {% else %}
          <div class="bg-white rounded-3xl border border-slate-200/70 shadow-sm overflow-hidden">
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="bg-slate-50 border-b border-slate-200/70 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                    <th class="py-3.5 px-5">Incident #</th>
                    <th class="py-3.5 px-5">Model & Defect</th>
                    <th class="py-3.5 px-5">Status</th>
                    <th class="py-3.5 px-5">Remarks</th>
                    <th class="py-3.5 px-5">Created</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-sm">
                  {% for row in incidents %}
                  <tr class="hover:bg-slate-50/60">
                    <td class="py-4 px-5 font-extrabold text-slate-900">{{ row.incident_number }}</td>
                    <td class="py-4 px-5">
                      <div class="font-semibold text-slate-800">{{ row.model_name }}</div>
                      <div class="text-xs text-slate-500">{{ row.defect_type }}</div>
                    </td>
                    <td class="py-4 px-5">
                      <span class="px-2.5 py-1 rounded-full text-xs font-bold {{ status_badge_class(row.status) }}">{{ row.status }}</span>
                    </td>
                    <td class="py-4 px-5 text-xs text-slate-600">{{ row.admin_remarks or '—' }}</td>
                    <td class="py-4 px-5 text-xs text-slate-500">{{ row.created_at }}</td>
                  </tr>
                  {% endfor %}
                </tbody>
              </table>
            </div>
          </div>
        {% endif %}
      {% endif %}
    {% endif %}
    """
    return render_page(
        "Customer 360° Lookup", body,
        mobile_query=mobile_query, customer=customer, incidents=incidents, searched=searched,
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True)
