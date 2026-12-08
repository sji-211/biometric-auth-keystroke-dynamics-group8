"""Offline evaluation from the MySQL database (keystroke_demo). Needs at least 2 enrolled users.
Usage: python evaluate.py   (MySQL must be running in XAMPP)
Genuine scores : each user's samples, scored leave-one-out (template built without that sample).
Impostor scores: every other user's samples, scored against this user's template.
Prints FAR / FRR / EER with the same scaled Manhattan score as the demo and saves eer_curve.png.
"""
import json, sys
import numpy as np
import matplotlib.pyplot as plt

import server  # reuses the same MySQL settings as the demo server

MIN_STD = 15  # ms, same as server.py

con = server.db()
cur = con.cursor()
cur.execute("SELECT name, features FROM samples ORDER BY id")
data = {}
for name, vec in cur.fetchall():
    data.setdefault(name, []).append(json.loads(vec))
con.close()
if len(data) < 2:
    sys.exit("Need at least 2 enrolled users in the database.")

def template(samples):
    a = np.array(samples)
    return a.mean(axis=0), np.maximum(a.std(axis=0), MIN_STD)

def dist(v, t):
    return float(np.mean(np.abs(np.array(v) - t[0]) / t[1]))

genuine, impostor = [], []
for name, S in data.items():
    loo = [dist(S[k], template(S[:k] + S[k + 1:])) for k in range(len(S))]
    base = np.mean(loo)
    genuine += [d / base for d in loo]
    t = template(S)
    impostor += [dist(v, t) / base for other, O in data.items() if other != name for v in O]
genuine, impostor = np.array(genuine), np.array(impostor)

grid = np.arange(0.5, 4.0, 0.01)
frr = np.array([(genuine > T).mean() for T in grid])    # real user rejected
far = np.array([(impostor <= T).mean() for T in grid])  # impostor accepted
i = int(np.argmin(np.abs(far - frr)))
print(f"users: {len(data)}, genuine scores: {len(genuine)}, impostor scores: {len(impostor)}")
print(f"EER ~ {100 * (far[i] + frr[i]) / 2:.1f}% at tolerance {grid[i]:.2f}")
for T in (1.1, 1.3, 1.5):
    j = int(round((T - 0.5) / 0.01))
    print(f"tolerance {T}: FRR {100 * frr[j]:.0f}%  FAR {100 * far[j]:.0f}%")

plt.plot(grid, 100 * far, label="FAR (impostor accepted)")
plt.plot(grid, 100 * frr, label="FRR (real user rejected)")
plt.axvline(grid[i], ls="--", color="gray")
plt.xlabel("Tolerance (threshold)"); plt.ylabel("Error rate (%)"); plt.legend()
plt.title("FAR / FRR vs threshold"); plt.savefig("eer_curve.png", dpi=150)
print("saved eer_curve.png")
