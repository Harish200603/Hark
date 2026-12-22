"""Flask web app: register and log in with a graphical password."""

from __future__ import annotations

import os
import re
from pathlib import Path

import cv2
import numpy as np
from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from io import BytesIO

from .auth import MAX_CLICKS, MIN_CLICKS, AuthError, UserStore
from .segmentation import draw_boundaries, segment_image

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")
ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
SAMPLE_DIR = Path(__file__).parent / "static" / "samples"


def create_app(data_dir: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("GPIS_SECRET_KEY", os.urandom(32))
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
    store = UserStore(data_dir or os.environ.get("GPIS_DATA_DIR", "data"))
    app.extensions["gpis_store"] = store

    def png_response(img: np.ndarray):
        ok, buf = cv2.imencode(".png", img)
        if not ok:
            abort(500)
        return send_file(BytesIO(buf.tobytes()), mimetype="image/png")

    def read_clicks():
        payload = request.get_json(silent=True) or {}
        clicks = payload.get("clicks", [])
        try:
            return [(float(c["x"]), float(c["y"])) for c in clicks]
        except (KeyError, TypeError, ValueError):
            raise AuthError("Bad click data.")

    @app.get("/")
    def index():
        return render_template("index.html", user=session.get("user"))

    # ---------------- registration ----------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        samples = sorted(p.name for p in SAMPLE_DIR.glob("*.png"))
        if request.method == "GET":
            return render_template("register.html", samples=samples)

        username = request.form.get("username", "").strip()
        if not USERNAME_RE.match(username):
            flash("Username must be 3 to 32 letters, digits or underscores.")
            return redirect(url_for("register"))
        if store.exists(username):
            flash("That username is already taken.")
            return redirect(url_for("register"))

        upload = request.files.get("image")
        sample = request.form.get("sample", "")
        if upload and upload.filename:
            if Path(upload.filename).suffix.lower() not in ALLOWED_EXT:
                flash("Upload a PNG, JPG, BMP or WEBP image.")
                return redirect(url_for("register"))
            data = np.frombuffer(upload.read(), np.uint8)
            image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        elif sample in samples:
            image = cv2.imread(str(SAMPLE_DIR / sample))
        else:
            flash("Choose an image to upload or pick a sample.")
            return redirect(url_for("register"))
        if image is None:
            flash("Couldn't read that image.")
            return redirect(url_for("register"))

        result = segment_image(image)
        store.save_pending(username, result.image, result.labels)
        session["pending_user"] = username
        return redirect(url_for("register_select"))

    @app.get("/register/select")
    def register_select():
        username = session.get("pending_user")
        if not username:
            return redirect(url_for("register"))
        n = int(store.load_labels(username).max()) + 1
        return render_template("select.html", mode="register", username=username,
                               n_segments=n, min_clicks=MIN_CLICKS, max_clicks=MAX_CLICKS,
                               image_url=url_for("segmented_image"))

    @app.post("/register/select")
    def register_submit():
        username = session.get("pending_user")
        if not username:
            return jsonify(ok=False, error="Registration expired, start again."), 400
        try:
            store.register(username, read_clicks())
        except AuthError as e:
            return jsonify(ok=False, error=str(e)), 400
        session.pop("pending_user", None)
        return jsonify(ok=True, redirect=url_for("login_user", username=username))

    @app.get("/img/segmented")
    def segmented_image():
        username = session.get("pending_user")
        if not username:
            abort(404)
        img = cv2.imread(str(store.image_path(username)))
        return png_response(draw_boundaries(img, store.load_labels(username)))

    # ---------------- login ----------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            return redirect(url_for("login_user", username=request.form.get("username", "").strip()))
        return render_template("login.html")

    @app.get("/login/<username>")
    def login_user(username):
        if not USERNAME_RE.match(username) or not store.exists(username):
            flash("No account with that username.")
            return redirect(url_for("login"))
        return render_template("select.html", mode="login", username=username,
                               min_clicks=1, max_clicks=MAX_CLICKS,
                               image_url=url_for("user_image", username=username))

    @app.post("/login/<username>")
    def login_submit(username):
        if not store.exists(username):
            return jsonify(ok=False, error="Unknown user."), 404
        try:
            ok = store.verify(username, read_clicks())
        except AuthError as e:
            return jsonify(ok=False, error=str(e)), 403
        if not ok:
            return jsonify(ok=False, error="Wrong graphical password."), 401
        session["user"] = username
        return jsonify(ok=True, redirect=url_for("dashboard"))

    @app.get("/img/user/<username>")
    def user_image(username):
        if not USERNAME_RE.match(username) or not store.exists(username):
            abort(404)
        return send_file(store.image_path(username), mimetype="image/png")

    @app.get("/dashboard")
    def dashboard():
        if "user" not in session:
            return redirect(url_for("login"))
        return render_template("dashboard.html", user=session["user"])

    @app.get("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

    return app
