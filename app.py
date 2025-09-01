import os, json, datetime as dt
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template, session, redirect
import pymysql
from werkzeug.security import generate_password_hash, check_password_hash

from ai_provider import suggest_recipes
from payments_intasend import create_checkout, validate_webhook

load_dotenv()

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.getenv("FLASK_SECRET", "dev-secret")

DB = dict(
    host=os.getenv("MYSQL_HOST","127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT","3306")),
    user=os.getenv("MYSQL_USER","root"),
    password=os.getenv("MYSQL_PASSWORD",""),
    database=os.getenv("MYSQL_DB","recipes_app"),
    cursorclass=pymysql.cursors.DictCursor,
    autocommit=True,
)

BASE_URL = os.getenv("BASE_URL","http://localhost:5000")
PREMIUM_PRICE = float(os.getenv("PREMIUM_PRICE","2000"))
PREMIUM_CURRENCY = os.getenv("PREMIUM_CURRENCY","KES")
FREE_TRIAL_DAYS = int(os.getenv("FREE_TRIAL_DAYS","7"))
FREE_SUGGESTION_LIMIT = int(os.getenv("FREE_SUGGESTION_LIMIT","5"))

def db():
    return pymysql.connect(**DB)

# ---------- Auth helpers ----------
def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    with db().cursor() as c:
        c.execute("SELECT * FROM users WHERE id=%s", (uid,))
        return c.fetchone()

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user():
            return jsonify({"error":"auth_required"}), 401
        return f(*args, **kwargs)
    return wrapper

# ---------- Paywall logic ----------
def can_use_ai(u: dict) -> tuple[bool,str|None]:
    if u["role"] == "premium":
        return True, None
    now = dt.datetime.utcnow()
    if u["trial_ends_at"] and now < u["trial_ends_at"]:
        return True, None
    if u["suggestions_made"] < FREE_SUGGESTION_LIMIT:
        return True, None
    return False, "Your free access has ended. Upgrade to Premium."

# ---------- Views ----------
@app.get("/")
def home():
    return render_template("index.html", user=current_user())

# ---------- Auth endpoints (simple email+password) ----------
@app.post("/api/register")
def register():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error":"email_and_password_required"}), 400
    with db().cursor() as c:
        c.execute("SELECT id FROM users WHERE email=%s", (email,))
        if c.fetchone():
            return jsonify({"error":"email_exists"}), 400
        trial_ends = (dt.datetime.utcnow() + dt.timedelta(days=FREE_TRIAL_DAYS))
        c.execute("""INSERT INTO users(email,password_hash,trial_ends_at)
                     VALUES(%s,%s,%s)""",
                  (email, generate_password_hash(password), trial_ends))
        c.execute("SELECT LAST_INSERT_ID() AS id")
        uid = c.fetchone()["id"]
    session["uid"] = uid
    return jsonify({"ok":True})

@app.post("/api/login")
def login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    with db().cursor() as c:
        c.execute("SELECT * FROM users WHERE email=%s", (email,))
        u = c.fetchone()
    if not u or not check_password_hash(u["password_hash"] or "", password):
        return jsonify({"error":"invalid_credentials"}), 400
    session["uid"] = u["id"]
    return jsonify({"ok":True})

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"ok":True})

# ---------- Suggest recipes ----------
@app.post("/api/suggest")
@login_required
def suggest():
    u = current_user()
    allowed, reason = can_use_ai(u)
    if not allowed:
        return jsonify({"error":"paywall", "message":reason}), 402

    data = request.get_json(force=True)
    ingredients = (data.get("ingredients") or "").strip()
    if not ingredients:
        return jsonify({"error":"ingredients_required"}), 400

    result = suggest_recipes(ingredients)  # {recipes:[{title,ingredients[],instructions[]}, ...]}
    recipes = result.get("recipes", [])[:3]

    saved_ids = []
    with db().cursor() as c:
        for r in recipes:
            c.execute("""INSERT INTO recipes(title,ingredients,instructions,source)
                         VALUES(%s,%s,%s,'ai')""",
                      (r["title"],
                       "\n".join(r.get("ingredients",[])),
                       "\n".join(r.get("instructions",[]))))
            c.execute("SELECT LAST_INSERT_ID() AS id")
            rid = c.fetchone()["id"]
            saved_ids.append(rid)
            c.execute("INSERT IGNORE INTO user_recipes(user_id, recipe_id) VALUES(%s,%s)", (u["id"], rid))
        c.execute("UPDATE users SET suggestions_made = suggestions_made + 1 WHERE id=%s", (u["id"],))

    return jsonify({"recipes":[
        {"id": rid, **recipes[i]} for i, rid in enumerate(saved_ids)
    ]})

# ---------- List saved recipes (JOIN users <-> recipes) ----------
@app.get("/api/my-recipes")
@login_required
def my_recipes():
    u = current_user()
    with db().cursor() as c:
        c.execute("""
            SELECT r.id, r.title, r.ingredients, r.instructions, r.created_at
            FROM recipes r
            INNER JOIN user_recipes ur ON ur.recipe_id = r.id
            WHERE ur.user_id = %s
            ORDER BY ur.saved_at DESC
        """, (u["id"],))
        rows = c.fetchall()
    return jsonify({"recipes": rows})

# ---------- Create IntaSend checkout & redirect ----------
@app.post("/api/pay/create")
@login_required
def pay_create():
    u = current_user()
    redirect_url = f"{os.getenv('BASE_URL')}/thank-you"
    url, raw = create_checkout(u["email"], PREMIUM_PRICE, PREMIUM_CURRENCY, redirect_url)
    # persist payment row
    with db().cursor() as c:
        c.execute("""INSERT INTO payments(user_id,provider,api_ref,invoice_id,status,amount,currency,checkout_url,payload_json)
                     VALUES(%s,'intasend',%s,%s,'pending',%s,%s,%s,%s)""",
                  (u["id"], raw.get("api_ref"), raw.get("invoice_id"), PREMIUM_PRICE, PREMIUM_CURRENCY, url, json.dumps(raw)))
    return jsonify({"checkout_url": url})

@app.get("/thank-you")
def thank_you():
    # The real source of truth is the webhook; this page is just a friendly post-payment screen.
    return "<h2>Thanks! We'll activate Premium as soon as payment is confirmed.</h2>"

# ---------- IntaSend webhook (set in dashboard) ----------
@app.post("/api/webhooks/intasend")
def webhook_intasend():
    payload = request.get_json(force=True, silent=True) or {}
    if not validate_webhook(payload):
        return ("bad challenge", 400)

    state = payload.get("state")         # PENDING, PROCESSING, COMPLETE, FAILED
    api_ref = payload.get("api_ref")     # the reference we created
    invoice_id = payload.get("invoice_id")

    # update payment row
    status_map = {"PENDING":"pending","PROCESSING":"pending","COMPLETE":"complete","FAILED":"failed"}
    new_status = status_map.get(state, "pending")

    with db().cursor() as c:
        c.execute("UPDATE payments SET status=%s, invoice_id=COALESCE(%s, invoice_id), payload_json=%s WHERE api_ref=%s",
                  (new_status, invoice_id, json.dumps(payload), api_ref))
        if new_status == "complete":
            # find the user and flip them to premium
            c.execute("SELECT user_id FROM payments WHERE api_ref=%s", (api_ref,))
            row = c.fetchone()
            if row:
                c.execute("UPDATE users SET role='premium' WHERE id=%s", (row["user_id"],))

    return ("ok", 200)

if __name__ == "__main__":
    app.run(debug=True)
