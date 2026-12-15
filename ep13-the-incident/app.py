import os
from flask import Flask, request, redirect
import redis

app = Flask(__name__)

VERSION = "2.0"

# Settings now come from OUTSIDE the code.
# The second value is the default, used when nothing is provided.
APP_TITLE = os.environ.get("APP_TITLE", "My Notes")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PASSWORD = os.environ.get("REDIS_PASSWORD")

db = redis.Redis(
    host=REDIS_HOST,
    port=6379,
    password=REDIS_PASSWORD,
    decode_responses=True,
)


@app.route("/")
def home():
    try:
        notes = db.lrange("notes", 0, -1)
    except redis.exceptions.AuthenticationError as e:
        return f"<h1>Database refused us</h1><pre>{e}</pre>", 500
    except redis.exceptions.ConnectionError as e:
        return f"<h1>Cannot reach the database</h1><pre>{e}</pre>", 500

    items = "".join(f"<li>{n}</li>" for n in notes)
    return f"""
    <h1>{APP_TITLE}</h1>
    <form method="post" action="/add">
      <input name="note" placeholder="Type a note here">
      <button type="submit">Save</button>
    </form>
    <p>Notes in the database: {len(notes)}</p>
    <ul>{items}</ul>
    <p><small>Notes app version {VERSION}</small></p>
    """


@app.route("/health")
def health():
    try:
        db.ping()
        return "ok", 200
    except redis.exceptions.RedisError:
        return "database unreachable", 503


@app.route("/add", methods=["POST"])
def add():
    note = request.form.get("note", "").strip()
    if note:
        db.rpush("notes", note)
    return redirect("/")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
