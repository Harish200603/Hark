# Graphical Password Using Image Segmentation

A Flask web app that replaces a typed password with a **graphical password**.
You choose an image, the app splits it into regions using **image segmentation (OpenCV)**,
and your password is the **order in which you click those regions**.

![Original image and its segments](docs/segmentation.png)

Final-year project, B.Sc. Computer Science, Karpagam Academy of Higher Education (2023 to 2026), by Harish Kailash.

## Why segmentation?

Classic click-based graphical passwords (e.g. PassPoints) store raw click coordinates and need a
fixed pixel tolerance, which is either too strict or too loose. Here the image is segmented first,
so a click is mapped to the **region** it falls in. Anywhere inside the sun counts as "sun".
That gives a natural, shape-aware tolerance, and the server never stores click coordinates.

## How it works

1. **Resize** the image to 640 px wide.
2. **Mean-shift filtering** (`cv2.pyrMeanShiftFiltering`) to flatten texture and noise while keeping edges.
3. **K-means clustering** (k = 10) in the **CIE Lab** colour space.
4. **Connected components**, so two separate objects of the same colour become two regions.
5. **Merge** regions that are too small (< 0.4% of the image) or too thin into their nearest neighbour.
6. **Relabel** regions in reading order.

Registration: the user clicks 3 to 8 regions (boundaries shown). The region IDs form a sequence
like `3-9-5-7`, which is stored only as a **salted hash** (Werkzeug PBKDF2/scrypt).

Login: the same image is shown **without boundaries**. Clicks are mapped to region IDs on the server
and checked against the hash. Three wrong attempts lock the account for 5 minutes.

## Security features

- Only a salted hash of the region sequence is stored, never coordinates or the sequence itself.
- Region boundaries are hidden on the login screen to resist shoulder surfing.
- Account lockout after 3 failed attempts (brute-force protection).
- Rules at registration: at least 3 clicks, at least 2 distinct regions, no repeated region back to back.

## Tech stack

Python, Flask, OpenCV, NumPy, SciPy, SQLite, HTML/CSS/JavaScript (canvas), pytest, GitHub Actions.

## Run it

```bash
git clone https://github.com/Harish200603/Hark.git
cd Hark
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000, register with your own image or a sample, then log in.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Project structure

```
gpis/
  segmentation.py   # OpenCV segmentation pipeline + click-to-region mapping
  auth.py           # SQLite user store, hashing, lockout
  app.py            # Flask routes
  templates/        # Jinja pages
  static/           # canvas click capture, styles, sample images
scripts/make_samples.py
tests/
```

## Future work

- Deep-learning segmentation (e.g. SAM or Mask R-CNN) for real photos.
- Shuffled or decoy images to further resist shoulder surfing.
- Mobile-friendly touch UI and two-factor login.

## License

Eclipse Public License 2.0 (see LICENSE)
