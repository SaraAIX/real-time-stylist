"""
The Real-Time Fashion Stylist (StyleSense AI)
Flask backend covering:
1. User Authentication Module (Signup, Login, Logout, hashed passwords, session)
2. Wardrobe Management Module (upload via request.files, secure_filename, os.makedirs)
3. Image Recognition Module (PyTorch CNN via model.py)
4. Filtering & Browsing Module (SQL WHERE filters by season & occasion)
5. Recommendation Module (complementary types + season/occasion SQL lookup)
"""

import os
from functools import wraps
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector

from model import FashionRecognizer, get_complementary_types

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-key")

UPLOAD_ROOT = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
SEASONS = ["Summer", "Winter", "Spring", "Autumn"]
OCCASIONS = ["Casual", "Formal", "Party", "Sports"]
CLOTHING_TYPES = [
    "Shirt",
    "T-Shirt",
    "Polo Shirt",
    "Pants",
    "Jeans",
    "Shorts",
    "Dress",
    "Jacket",
    "Shoes",
]

os.makedirs(UPLOAD_ROOT, exist_ok=True)

_recognizer = None


def get_recognizer():
    global _recognizer
    if _recognizer is None:
        weights_path = os.environ.get("MODEL_WEIGHTS_PATH")
        _recognizer = FashionRecognizer(weights_path=weights_path)
    return _recognizer


def get_db_connection():
    return mysql.connector.connect(
        host=os.environ.get("MYSQL_HOST", "localhost"),
        user=os.environ.get("MYSQL_USER", "root"),
        password=os.environ.get("MYSQL_PASSWORD", ""),
        database=os.environ.get("MYSQL_DATABASE", "fashion_stylist"),
    )


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("signin"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        gender = request.form.get("gender", "").strip()

        if not all([first_name, last_name, email, password, gender]):
            flash("All fields are required.", "danger")
            return render_template("signup.html")

        password_hash = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO users (first_name, last_name, email, gender, password_hash)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (first_name, last_name, email, gender, password_hash),
            )
            conn.commit()
            flash("Account created successfully. Please sign in.", "success")
            return redirect(url_for("signin"))
        except mysql.connector.IntegrityError:
            flash("An account with this email already exists.", "danger")
        finally:
            cursor.close()
            conn.close()

    return render_template("signup.html")


@app.route("/signin", methods=["GET", "POST"])
def signin():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT user_id, first_name, gender, password_hash FROM users WHERE email = %s",
            (email,),
        )
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["user_id"]
            session["gender"] = user["gender"]
            session["first_name"] = user["first_name"]
            return redirect(url_for("view_items"))

        flash("Invalid email or password.", "danger")

    return render_template("signin.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("index"))


@app.route("/add-item", methods=["GET", "POST"])
@login_required
def add_item():
    if request.method == "POST":
        clothing_type = request.form.get("clothing_type", "").strip()
        season = request.form.get("season", "").strip()
        occasion = request.form.get("occasion", "").strip()
        file = request.files.get("image")

        if not file or file.filename == "" or not allowed_file(file.filename):
            flash("Please upload a valid image file (png, jpg, jpeg, webp).", "danger")
            return render_template(
                "add_item.html",
                clothing_types=CLOTHING_TYPES,
                seasons=SEASONS,
                occasions=OCCASIONS,
            )

        user_id = session["user_id"]
        user_folder = os.path.join(UPLOAD_ROOT, f"user_{user_id}")
        os.makedirs(user_folder, exist_ok=True)

        filename = secure_filename(file.filename)
        save_path = os.path.join(user_folder, filename)
        file.save(save_path)

        rel_path = os.path.join("uploads", f"user_{user_id}", filename).replace("\\", "/")

        predicted_label = get_recognizer().predict(save_path)
        if not clothing_type:
            clothing_type = predicted_label.title()

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO wardrobe_items
                (user_id, clothing_type, season, occasion, image_path, predicted_label)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (user_id, clothing_type, season, occasion, rel_path, predicted_label),
        )
        conn.commit()
        cursor.close()
        conn.close()

        flash(f"Item added! Predicted label: {predicted_label}", "success")
        return redirect(url_for("view_items"))

    return render_template(
        "add_item.html",
        clothing_types=CLOTHING_TYPES,
        seasons=SEASONS,
        occasions=OCCASIONS,
    )


@app.route("/view-items")
@login_required
def view_items():
    user_id = session["user_id"]
    selected_season = request.args.get("season", "").strip()
    selected_occasion = request.args.get("occasion", "").strip()

    query = "SELECT * FROM wardrobe_items WHERE user_id = %s"
    params = [user_id]

    if selected_season in SEASONS:
        query += " AND season = %s"
        params.append(selected_season)

    if selected_occasion in OCCASIONS:
        query += " AND occasion = %s"
        params.append(selected_occasion)

    query += " ORDER BY created_at DESC"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, tuple(params))
    items = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template(
        "view_items.html",
        items=items,
        seasons=SEASONS,
        occasions=OCCASIONS,
        selected_season=selected_season,
        selected_occasion=selected_occasion,
    )


@app.route("/delete-item/<int:item_id>", methods=["POST"])
@login_required
def delete_item(item_id):
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT image_path FROM wardrobe_items WHERE item_id = %s AND user_id = %s",
        (item_id, user_id),
    )
    item = cursor.fetchone()
    if item:
        full_path = os.path.join("static", item["image_path"])
        if os.path.exists(full_path):
            os.remove(full_path)
        cursor.execute(
            "DELETE FROM wardrobe_items WHERE item_id = %s AND user_id = %s",
            (item_id, user_id),
        )
        conn.commit()
        flash("Item deleted from your wardrobe.", "info")
    cursor.close()
    conn.close()
    return redirect(url_for("view_items"))


def _fetch_recommendations(user_id, complementary_types, season=None, occasion=None):
    if not complementary_types:
        return []

    placeholders = ", ".join(["%s"] * len(complementary_types))
    query = f"""
        SELECT * FROM wardrobe_items
        WHERE user_id = %s
          AND (
              LOWER(clothing_type) IN ({placeholders})
              OR LOWER(predicted_label) IN ({placeholders})
          )
    """
    lowered = [t.lower() for t in complementary_types]
    params = [user_id] + lowered + lowered

    if season in SEASONS:
        query += " AND season = %s"
        params.append(season)
    if occasion in OCCASIONS:
        query += " AND occasion = %s"
        params.append(occasion)

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, tuple(params))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return results


@app.route("/recommend", methods=["GET", "POST"])
@login_required
def recommend():
    prediction = None
    uploaded_image = None
    recommended_types = []
    recommended_items = []
    selected_season = request.args.get("season", "")
    selected_occasion = request.args.get("occasion", "")

    item_id = request.args.get("item_id", type=int)
    if request.method == "GET" and item_id:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM wardrobe_items WHERE item_id = %s AND user_id = %s",
            (item_id, session["user_id"]),
        )
        item = cursor.fetchone()
        cursor.close()
        conn.close()
        if item:
            prediction = item["predicted_label"] or item["clothing_type"]
            uploaded_image = item["image_path"]
            selected_season = selected_season or item["season"]
            selected_occasion = selected_occasion or item["occasion"]
            recommended_types = get_complementary_types(prediction)
            recommended_items = _fetch_recommendations(
                session["user_id"], recommended_types, selected_season, selected_occasion
            )

    if request.method == "POST":
        selected_season = request.form.get("season", "").strip()
        selected_occasion = request.form.get("occasion", "").strip()
        file = request.files.get("image")

        if not file or file.filename == "" or not allowed_file(file.filename):
            flash("Please upload a valid clothing image.", "danger")
        else:
            user_id = session["user_id"]
            temp_folder = os.path.join(UPLOAD_ROOT, f"user_{user_id}", "queries")
            os.makedirs(temp_folder, exist_ok=True)
            filename = secure_filename(file.filename)
            save_path = os.path.join(temp_folder, filename)
            file.save(save_path)

            uploaded_image = os.path.join(
                "uploads", f"user_{user_id}", "queries", filename
            ).replace("\\", "/")

            prediction = get_recognizer().predict(save_path)
            recommended_types = get_complementary_types(prediction)
            recommended_items = _fetch_recommendations(
                user_id, recommended_types, selected_season, selected_occasion
            )

    return render_template(
        "recommend.html",
        seasons=SEASONS,
        occasions=OCCASIONS,
        selected_season=selected_season,
        selected_occasion=selected_occasion,
        prediction=prediction,
        uploaded_image=uploaded_image,
        recommended_types=recommended_types,
        recommended_items=recommended_items,
    )


if __name__ == "__main__":
    app.run(debug=True)
