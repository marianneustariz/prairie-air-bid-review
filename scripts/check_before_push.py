"""Before the first push to GitHub: list what git would commit and look for passwords or keys.

    python scripts/check_before_push.py

Run it inside the project after `git init` and `git add .`. It prints every staged file, and stops with an error if
.env, .streamlit/secrets.toml or a .db file is staged, or if a file looks like it holds a password, key or token.
It changes nothing. Read the list yourself before you say yes to the push.
"""
import re
import subprocess
import sys

BAD_NAMES = re.compile(r"(^|/)(\.env|secrets\.toml)$|\.db$|\.sqlite$")
SECRET = re.compile(r"(DB_PASSWORD|password|passwd|api[_-]?key|secret|token)\s*[=:]\s*['\"]?[^\s'\"#]{4,}", re.I)
ALLOWED = {"scripts/check_before_push.py", "scripts/check_cloud_db.py"}


def main():
    files = subprocess.run(["git", "diff", "--cached", "--name-only"], capture_output=True, text=True, check=True).stdout.split()
    if not files:
        raise SystemExit("Nothing staged. Run `git add .` first.")
    problems = []
    for f in files:
        print("  ", f)
        if BAD_NAMES.search(f):
            problems.append(f"{f}: this file must never be committed")
        elif f not in ALLOWED and not f.endswith((".png", ".pdf", ".xlsx", ".zip")):
            try:
                for n, line in enumerate(open(f, encoding="utf-8", errors="ignore"), 1):
                    if SECRET.search(line) and "example" not in f:
                        problems.append(f"{f}:{n}: looks like a password or key: {line.strip()[:60]}")
            except (IsADirectoryError, FileNotFoundError):
                pass
    print(f"\n{len(files)} files staged.")
    if problems:
        print("STOP, do not push:\n  " + "\n  ".join(problems))
        sys.exit(1)
    print("No secret files or passwords found. Read the list above, then push if it looks right.")


if __name__ == "__main__":
    main()
