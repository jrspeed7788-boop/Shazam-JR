import asyncio
import importlib
import os
import sqlite3
import subprocess
import tempfile
from functools import wraps

from flask import (Flask, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "jr_shazam.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "o'zgartiring-bu-kalitni")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT, artist TEXT, cover TEXT, url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """
    )
    db.commit()
    db.close()


# -------------------------------------------------------------------- auth
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify(error="Davom etish uchun tizimga kiring."), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_user():
    return {"current_user": session.get("user_name")}


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or "@" not in email or len(password) < 6:
            flash("Ism, to'g'ri email va kamida 6 belgili parol kiriting.")
            return render_template("signup.html", name=name, email=email)
        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("Bu email bilan hisob allaqachon mavjud.")
            return render_template("signup.html", name=name, email=email)
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        session["user_id"], session["user_name"] = user["id"], user["name"]
        return redirect(url_for("index"))
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"], session["user_name"] = user["id"], user["name"]
            return redirect(url_for("index"))
        flash("Email yoki parol noto'g'ri.")
        return render_template("login.html", email=email)
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------ pages
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/history")
@login_required
def history():
    rows = get_db().execute(
        "SELECT * FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 100",
        (session["user_id"],),
    ).fetchall()
    return render_template("history.html", rows=rows)


# -------------------------------------------------------------- recognition
async def _recognize(path):
    Shazam = importlib.import_module("shazamio").Shazam
    shazam = Shazam()
    if hasattr(shazam, "recognize"):
        return await shazam.recognize(path)
    return await shazam.recognize_song(path)  # eski shazamio versiyalari


def _convert_to_wav(source_path, output_path):
    conversion = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-i", source_path, "-t", "15", "-vn", "-ac", "1",
            "-ar", "44100", "-sample_fmt", "s16", output_path,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
        check=False,
    )
    if conversion.returncode:
        raise ValueError(
            "Audio faylini o'qib bo'lmadi. Boshqa audio fayl bilan urinib ko'ring."
        )


@app.route("/api/recognize", methods=["POST"])
@login_required
def recognize():
    audio = request.files.get("audio")
    if audio is None:
        return jsonify(error="Audio yuborilmadi."), 400

    suffix = os.path.splitext(audio.filename or "")[1] or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        audio.save(tmp.name)
        tmp_path = tmp.name

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as wav:
        wav_path = wav.name

    try:
        _convert_to_wav(tmp_path, wav_path)
        result = asyncio.run(_recognize(wav_path))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except subprocess.TimeoutExpired:
        return jsonify(error="Audio tayyorlash vaqti tugadi. Qisqaroq audio yuboring."), 400
    except FileNotFoundError:
        return jsonify(error="FFmpeg topilmadi. Serverda FFmpeg o'rnatilganini tekshiring."), 500
    except Exception as exc:  # tarmoq yoki ffmpeg xatosi
        return jsonify(error=f"Tanib bo'lmadi: {exc}"), 500
    finally:
        for path in (tmp_path, wav_path):
            try:
                os.remove(path)
            except OSError:
                pass

    track = (result or {}).get("track")
    if not track:
        return jsonify(found=False)

    images = track.get("images", {})
    sections = track.get("sections", [])
    meta = {}
    if sections:
        for item in sections[0].get("metadata", []):
            meta[item.get("title")] = item.get("text")

    song = {
        "found": True,
        "title": track.get("title", ""),
        "artist": track.get("subtitle", ""),
        "cover": images.get("coverarthq") or images.get("coverart") or "",
        "url": track.get("url") or track.get("share", {}).get("href", ""),
        "genre": track.get("genres", {}).get("primary", ""),
        "album": meta.get("Album", ""),
        "released": meta.get("Released", ""),
    }

    db = get_db()
    db.execute(
        "INSERT INTO history (user_id, title, artist, cover, url) VALUES (?,?,?,?,?)",
        (session["user_id"], song["title"], song["artist"], song["cover"], song["url"]),
    )
    db.commit()
    return jsonify(song)


init_db()

if __name__ == "__main__":
   app.run(debug=True, port=5001)
