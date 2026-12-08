# Keystroke Dynamics: Biometric Authentication Demo

**Course:** CYSE 304 Biometric Authentication
**Topic:** #7 Keystroke Dynamics
**Group:** 8

## Group members

| Name | Student ID |
|---|---|
| Saja Badar AlBalushi | 2316235 |
| Fatma Abdullah AlJabri | 2316556 |

## About the technique

Keystroke dynamics is a behavioral biometric that identifies a person by *how* they type, not *what* they type. For every key press the system records when the key goes down and when it is released. From these timestamps it computes two features:

- **Dwell time:** how long a key is held down.
- **Flight time:** the gap between releasing one key and pressing the next.

For the fixed phrase `my secure passphrase` (20 keys) each attempt gives 39 numbers: 20 dwell times and 19 flight times.

## How the demo works

This is a **1:1 verification** system: the user chooses a name (the claimed identity) and the system checks the typing against that user's template only.

1. **Capture (JavaScript):** `keydown` and `keyup` timestamps are taken with `performance.now()` and turned into the 39 features. Attempts with typos or Backspace are rejected.
2. **Enrollment:** the user types the phrase 12 times. The 12 samples are stored in MySQL.
3. **Template (Python):** for each of the 39 features the server computes the mean and standard deviation of the 12 samples (standard deviation has a minimum of 15 ms).
4. **Distance:** a new attempt is compared with the template using a scaled Manhattan distance: the average of `|value - mean| / std` over all features.
5. **Score:** the distance is divided by a baseline (how far the user's own samples are from the template, measured leave-one-out). A score of 1.0 means "as close as the user's own samples".
6. **Decision:** the attempt is accepted if the score is at most the tolerance (threshold). The default is 1.3 and it can be changed with the slider in the page.

No machine learning is used; the method is a statistical comparison with each user's own samples.

## Tools and versions

| Tool | Version | Used for |
|---|---|---|
| Python | Python 3.13.0 | Server, template and matching |
| mysql-connector-python | 26.10.0 | Python to MySQL connection |
| numpy | 2.5.5 | `evaluate.py` |
| matplotlib | 3.11.2 | `evaluate.py` (FAR/FRR curve) |
| XAMPP (MySQL/MariaDB, phpMyAdmin) | 8.2.12 | Database |
| Google Chrome | 158.0.8127.108 | Running the demo |
| JavaScript | plain, no libraries | Typing capture and interface |

## Repository structure

```
code/
  index.html     Web interface and typing capture (JavaScript)
  server.py      Server: MySQL storage, template, distance, score
  evaluate.py    Offline FAR / FRR / EER from the database
slides/          Presentation
requirements.txt
README.md
```

## Run the demo locally

**Requirements:** Python 3, and MySQL running through XAMPP on port 3306 (default user `root`, empty password).

1. **Start MySQL:** open the XAMPP Control Panel and click Start next to MySQL. (Start Apache too if you want to open phpMyAdmin.)
2. **Install the libraries:**
   ```
   pip install -r requirements.txt
   ```
3. **Start the server** from the repository folder:
   ```
   python code/server.py
   ```
   On Windows you may need `py` instead of `python`. The database `keystroke_demo` and its tables (`users`, `samples`, `attempts`) are created automatically.
4. **Open** `http://localhost:8000` in Chrome. Do not open `index.html` directly.
5. **Enroll (Step 1):** type a user name, then type `my secure passphrase` and press Enter, 12 times. Type naturally and do not use Backspace.
6. **Verify (Step 2):** choose the name from the list, type the phrase and press Enter. The page shows ACCEPT or REJECT, the score, and a chart comparing the attempt with the template. Ask another person to type as the same user to see a reject case.
7. **Optional evaluation:** after at least two users are enrolled, run
   ```
   python code/evaluate.py
   ```
   It computes FAR, FRR and EER from the stored samples and saves `eer_curve.png`.

If MySQL has a password or a different address, set the environment variables `DB_PASSWORD`, `DB_HOST`, `DB_PORT` or `DB_USER` before starting the server.

## Dataset and data privacy

No public dataset was used. All typing samples were collected by the group members while testing the demo. The data is stored only in the local MySQL database and is **not** included in this repository, because typing patterns are biometric data.

## Sample output

![Accept case](demo-running/Accept.png)
![Reject case](demo-running/Reject.png)

## Limitations

- Only 12 samples per user and one fixed phrase.
- The default tolerance (1.3) is a starting value and should be tuned with real data, for example with `evaluate.py`.
- Typing changes with tiredness and keyboard type, and typing rhythm can be imitated (see the robot attack study below).

## References

1. K. S. Killourhy and R. A. Maxion, "Comparing Anomaly-Detection Algorithms for Keystroke Dynamics," IEEE/IFIP DSN, 2009, pp. 125-134. DOI: 10.1109/DSN.2009.5270346
2. R. Yu et al., "Robot Mimicry Attack on Keystroke-Dynamics User Identification and Authentication System," IEEE ICRA, 2023. DOI: 10.1109/ICRA48891.2023.10161423
3. A. Acien et al., "TypeNet: Scaling up Keystroke Biometrics," arXiv:2004.03627, 2020.
4. BioCatch, "What is behavioral biometrics?" https://www.biocatch.com/what-is-behavioral-biometrics
5. BioCatch, "What is behavioral intelligence?" https://www.biocatch.com/blog/what-is-behavioral-intelligence
6. Coursera identity verification article, ACM Ubiquity. https://ubiquity.acm.org/article.cfm?id=2591684

## Acknowledgements

The scaled Manhattan distance approach follows the keystroke dynamics literature (reference 1); the implementation is our own. The demo code, presentation and README draft were written with the help of Claude
