"""Keystroke dynamics demo server: stores users in MySQL (XAMPP) and does the matching.
1) Start MySQL in the XAMPP Control Panel   2) python server.py   3) open http://localhost:8000
The database 'keystroke_demo' and its tables are created automatically.
"""
import json, os, statistics, sys
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import mysql.connector

HERE = Path(__file__).parent
PORT = int(os.environ.get("PORT", 8000))
DB_NAME = os.environ.get("DB_NAME", "keystroke_demo")
DB_CFG = dict(                      # XAMPP defaults: user root, empty password
    host=os.environ.get("DB_HOST", "127.0.0.1"),
    port=int(os.environ.get("DB_PORT", 3306)),
    user=os.environ.get("DB_USER", "root"),
    password=os.environ.get("DB_PASSWORD", ""),
)
MIN_STD = 15        # ms, avoids dividing by a tiny standard deviation
N_ENROLL = 12       # samples required to enroll
N_FEATURES = 39     # 20 dwell + 19 flight for "my secure passphrase"

def db():
    return mysql.connector.connect(database=DB_NAME, **DB_CFG)

@contextmanager
def cursor():
    con = db()
    try:
        cur = con.cursor(dictionary=True)
        yield cur
        con.commit()
    finally:
        con.close()

def init():
    con = mysql.connector.connect(**DB_CFG)
    cur = con.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4")
    cur.execute(f"USE `{DB_NAME}`")
    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        name VARCHAR(40) PRIMARY KEY,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS samples(
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(40) NOT NULL,
        features TEXT NOT NULL,
        FOREIGN KEY (name) REFERENCES users(name) ON DELETE CASCADE)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS attempts(
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(40) NOT NULL,
        features TEXT NOT NULL,
        score DOUBLE NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (name) REFERENCES users(name) ON DELETE CASCADE)""")
    con.commit()
    con.close()

# ---------- matching: template + scaled Manhattan distance ----------
def stats(samples):
    cols = list(zip(*samples))
    mean = [statistics.fmean(c) for c in cols]
    std = [max(statistics.pstdev(c), MIN_STD) for c in cols]
    return mean, std

def dist(v, mean, std):
    return statistics.fmean(abs(x - m) / s for x, m, s in zip(v, mean, std))

def template(samples):
    mean, std = stats(samples)
    # leave-one-out baseline: each sample is scored against a template built without it
    loo = [dist(samples[k], *stats(samples[:k] + samples[k + 1:])) for k in range(len(samples))]
    return mean, std, statistics.fmean(loo)

def valid_vec(v):
    return isinstance(v, list) and len(v) == N_FEATURES and all(isinstance(x, (int, float)) for x in v)

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, obj, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            self._get()
        except mysql.connector.Error as e:
            self.reply(500, {"error": f"Database error: {e}. Is MySQL running in XAMPP?"})

    def do_POST(self):
        try:
            self._post()
        except mysql.connector.Error as e:
            self.reply(500, {"error": f"Database error: {e}. Is MySQL running in XAMPP?"})

    def _get(self):
        if self.path == "/api/users":
            with cursor() as c:
                c.execute("SELECT name FROM users ORDER BY name")
                names = [r["name"] for r in c.fetchall()]
            return self.reply(200, {"users": names})
        if self.path in ("/", "/index.html"):
            return self.reply(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        self.reply(404, {"error": "Not found"})

    def _post(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            name = str(data.get("name", "")).strip()
        except (ValueError, AttributeError):
            return self.reply(400, {"error": "Bad request"})
        if not name or len(name) > 40:
            return self.reply(400, {"error": "Enter a user name (max 40 characters)."})

        if self.path == "/api/enroll":
            samples = data.get("samples")
            if not (isinstance(samples, list) and len(samples) == N_ENROLL and all(valid_vec(s) for s in samples)):
                return self.reply(400, {"error": f"Need {N_ENROLL} valid samples."})
            with cursor() as c:
                c.execute("SELECT 1 FROM users WHERE name=%s", (name,))
                if c.fetchone():
                    return self.reply(409, {"error": "This name already exists. Choose another name."})
                c.execute("INSERT INTO users(name) VALUES (%s)", (name,))
                c.executemany("INSERT INTO samples(name, features) VALUES (%s, %s)", [(name, json.dumps(s)) for s in samples])
            return self.reply(200, {"ok": True})

        if self.path == "/api/verify":
            vec = data.get("vector")
            if not valid_vec(vec):
                return self.reply(400, {"error": "Invalid typing data."})
            with cursor() as c:
                c.execute("SELECT features FROM samples WHERE name=%s ORDER BY id", (name,))
                rows = c.fetchall()
                if not rows:
                    return self.reply(404, {"error": "Unknown user."})
                mean, std, base = template([json.loads(r["features"]) for r in rows])
                score = dist(vec, mean, std) / base   # 1.0 = as close as the user's own samples
                c.execute("INSERT INTO attempts(name, features, score) VALUES (%s,%s,%s)", (name, json.dumps(vec), score))
            return self.reply(200, {"score": score, "mean": mean, "std": std})

        if self.path == "/api/delete":
            with cursor() as c:
                c.execute("DELETE FROM users WHERE name=%s", (name,))   # samples/attempts are deleted by CASCADE
            return self.reply(200, {"ok": True})

        self.reply(404, {"error": "Not found"})

if __name__ == "__main__":
    try:
        init()
    except mysql.connector.Error as e:
        sys.exit(f"Cannot connect to MySQL ({e}).\nOpen the XAMPP Control Panel and click Start next to MySQL, then run this again.")
    print(f"Open http://localhost:{PORT}  (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
