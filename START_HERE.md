# Start here: step by step

Everything happens in **VS Code** on your Mac. The project uses one database: the **class MySQL database** your instructor
gives you. There is no SQLite. Commands go in VS Code's terminal (menu **Terminal → New Terminal**).

## 1. Open the project in VS Code (5 minutes)
1. Unzip `prairie-air-bid-review.zip` (double-click it), and move the folder somewhere you keep course work, e.g. Documents.
2. In VS Code: **File → Open Folder…** and pick `prairie-air-bid-review`.
3. In the terminal, set up Python once:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   Each time you open a new terminal later, run `source .venv/bin/activate` first.

## 2. Get your database login (wait for the instructor)
1. Email your instructor, subject **"ITOM4336 Cloud database"**. The reply has five values: server (host), port, username,
   database, password.
2. Make the two secret files and type the five values into **both** (yourself, not in a chat):
   ```bash
   cp .env.example .env
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```
   Open each one in VS Code and fill in `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`.
   These files never go to GitHub (`.gitignore` blocks them).
3. Check the login: `python scripts/check_cloud_db.py` should print `Connected. User: ... Database: ...`.
4. Change the starting password, run: `python scripts/check_cloud_db.py --change-password` (no quotes or backslashes in it).
   Then put the new password in `.env` **and** `.streamlit/secrets.toml`.

## 3. Put the existing results into the database
The folder already has 11 runs from the build session (in `work/runs/`). To save them:
```bash
python scripts/load_all_runs.py                              # shows what it would save; writes nothing
python scripts/load_all_runs.py --yes --approved-by Marianne # saves it
```

## 4. Open the dashboard
```bash
streamlit run app/dashboard.py
```
Your browser opens http://localhost:8501. The sidebar should say "Data: MySQL database ai_...". Pick an event in the sidebar.
Stop it with Ctrl+C in the terminal.

## 5. Set up Claude Code and the Chrome DevTools MCP
1. Install Claude Code if you haven't, then in the VS Code terminal run `claude` from the project folder.
2. The project file `.mcp.json` registers the Chrome DevTools MCP. Approve it when Claude Code asks, then type `/mcp`:
   `chrome-devtools` should show as connected. (It needs Google Chrome and Node.js. If it's missing, see the course's Chrome
   DevTools MCP Guide.)

## 6. Do your two real runs (these are the ones you hand in)
In Claude Code:
```
/review-bids data/raw/events/EV-2026-03
```
Claude runs the steps and the four agents, then **asks you before saving to the database**: read the numbers and say yes or no.
At the end it opens the dashboard with the Chrome DevTools MCP and saves a screenshot in `work/runs/<run>/`.
Then do a second run on a different event, e.g. `EV-2026-08`. Try `EV-TEST-BROKEN` too: it is the broken-file test.

Write down anything the agents got wrong and how you caught it: you need one example for the presentation.

## 7. Fill in your own ranking and check the results
1. Before you look at the dashboard for an event, open `data/manual_ranking.csv` and write your own top supplier for
   EV-2026-01 to 05 (look at the bid files in `data/raw/events/.../bids/`).
2. Run `python scripts/evaluate.py`. It writes `work/evaluation.md`: the catch rate and whether your picks match.
3. Optional, real benchmarks: `python scripts/fetch_benchmarks.py` downloads public USAspending contract data.

## 8. Optional: look at the database inside VS Code
Install the **SQLTools** extension and its **SQLTools MySQL/MariaDB** driver. Add a connection with the same five values.
You can then browse the tables (`scores`, `flags`, `bids`...) and run queries, which helps when someone asks where a number
on the dashboard comes from.

## 9. Put the dashboard online (cloud bonus, +10)
1. Make a free GitHub account, and sign in to https://share.streamlit.io with it.
2. In the VS Code terminal:
   ```bash
   git init
   git add .
   python scripts/check_before_push.py
   ```
   Read the file list. It must say "No secret files or passwords found".
3. Create a **public** repository on github.com (e.g. `prairie-air-dashboard`), then:
   ```bash
   git commit -m "Prairie Air bid review"
   git branch -M main
   git remote add origin https://github.com/<your-username>/prairie-air-dashboard.git
   git push -u origin main
   ```
4. On share.streamlit.io: **Create app** → your repository → branch `main` → main file `app/dashboard.py` →
   **Advanced settings**: choose your Python version, and paste the whole contents of `.streamlit/secrets.toml` into
   **Secrets** → **Deploy**.
5. Open the link in a private browser window and check it shows your data. Put the link and a screenshot in the report.

## 10. Before you submit
- [ ] Two of your own `/review-bids` runs in `work/runs/`, each with a `dashboard.png`
- [ ] `decisions.md`: every "Draft" decision confirmed or changed by you
- [ ] Report (start from `docs/report_draft.md`), with the AI-use statement
- [ ] Synthesis written by you, no AI (1 to 2 pages)
- [ ] Zip the folder **without** `.env` and `.streamlit/secrets.toml`
