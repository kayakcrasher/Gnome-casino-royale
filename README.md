# Gnome's Casino

A local Texas Hold'em table with a woodland theme — chips are "acorns," the felt is lantern-lit, and three gnome opponents (Bramble, Thistle, Old Oak) play against you.

## Run it

```
cd gnomes_casino
pip install -r requirements.txt
python app.py
```

Then open http://localhost:8000 in your browser.

## What's in here

- `app.py` / `engine.py` — your original Flask backend and poker engine (unchanged).
- `templates/index.html`, `static/style.css`, `static/app.js` — the new frontend: a poker table UI themed around the game's own world (acorn chips, lantern glow on whoever's turn it is, parchment-style cards).
- Everything talks to your existing API endpoints (`/api/state`, `/api/new_hand`, `/api/action`, `/api/reset`) exactly as they're defined — no backend changes were needed to wire this up.

## Deploying to Render (or similar)

**Important:** the game's state lives in one in-memory Python variable
(`game` in `app.py`) — there's no database or session store. That means it
must run as **exactly one worker/process**. If a host runs more than one,
different requests can land on different copies of the table. It also
means everyone who opens the URL joins the *same* table — fine for playing
solo or sharing with one other person to watch, not meant for many
simultaneous players.

Steps for Render:

1. Push this folder to a GitHub repo (Render deploys from a repo, not a zip
   upload).
2. On Render: **New → Web Service**, connect the repo.
3. Settings:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** leave blank — Render reads the `Procfile`, which
     runs `gunicorn -w 1 --threads 4 -b 0.0.0.0:$PORT app:app`. The `-w 1`
     is the important part; don't raise it.
   - **Instance type:** the free tier is enough for this.
4. Deploy. Render assigns you a `https://your-app.onrender.com` URL.

Free-tier Render instances spin down when idle and take ~30–60s to wake
back up on the next request — the first load after a quiet period will
feel slow, that's normal.

**Fly.io** works the same way but wants a `Dockerfile` instead of a
`Procfile`. Say so and I'll add one — it's a few lines that just installs
`requirements.txt` and runs the same gunicorn command.

## Side pots

`engine.py` now builds proper side pots at showdown. If a player goes all-in for less than others keep betting, the extra money forms a separate side pot that only the players who covered it can win — the short stack's winnings are capped at what they put in.
