#!/usr/bin/env python3
"""Publish main, milestone-v1 tag, and gh-pages branch using GIT_ASKPASS without echoing secrets."""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

TOKEN = os.getenv("GITHUB_TOKEN")
if not TOKEN:
    print("ERROR: GITHUB_TOKEN not found in .env")
    sys.exit(1)

OWNER = "hoveiser"
REPO = "prophet-syndicate"
DIST = ROOT / "frontend" / "dist"

# Create a temporary askpass script
with tempfile.NamedTemporaryFile("w", delete=False, suffix=".sh") as f:
    f.write(f'#!/bin/sh\nexec echo "{TOKEN}"\n')
    askpass_path = f.name

os.chmod(askpass_path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)

env = os.environ.copy()
env["GIT_ASKPASS"] = askpass_path
env["GIT_TERMINAL_PROMPT"] = "0"
env["GITHUB_TOKEN"] = TOKEN

remote_url = f"https://{OWNER}@github.com/{OWNER}/{REPO}.git"

try:
    print("1. Pushing main branch to origin...")
    res = subprocess.run(["git", "push", remote_url, "main"], cwd=str(ROOT), env=env, capture_output=True, text=True)
    if res.returncode != 0:
        print("Git push main error:", res.stderr)
        sys.exit(1)
    print("Successfully pushed main!")

    print("2. Pushing milestone-v2 tag to origin...")
    res = subprocess.run(["git", "push", "--force", remote_url, "milestone-v2"], cwd=str(ROOT), env=env, capture_output=True, text=True)
    if res.returncode != 0:
        print("Git push tag error:", res.stderr)
        sys.exit(1)
    print("Successfully pushed milestone-v2 tag!")

    print("3. Deploying gh-pages branch...")
    staging = Path(tempfile.mkdtemp(prefix="syndicate-gh-pages-"))
    shutil.copytree(DIST, staging, dirs_exist_ok=True)
    (staging / ".nojekyll").write_text("", encoding="utf-8")
    
    subprocess.run(["git", "init", "-b", "gh-pages"], cwd=str(staging), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", OWNER], cwd=str(staging), check=True)
    subprocess.run(["git", "config", "user.email", f"{OWNER}@users.noreply.github.com"], cwd=str(staging), check=True)
    subprocess.run(["git", "add", "-A", "-f"], cwd=str(staging), check=True)
    subprocess.run(["git", "commit", "-m", "Deploy ProphetSyndicate Milestone v2 desk"], cwd=str(staging), check=True)
    
    res = subprocess.run(["git", "push", "--force", remote_url, "gh-pages"], cwd=str(staging), env=env, capture_output=True, text=True)
    if res.returncode != 0:
        print("Git push gh-pages error:", res.stderr)
        sys.exit(1)
    print("Successfully pushed gh-pages!")
    shutil.rmtree(staging, ignore_errors=True)

finally:
    if os.path.exists(askpass_path):
        os.remove(askpass_path)

print("4. Verifying live deployment on https://hoveiser.github.io/prophet-syndicate/ ...")
dapp_url = f"https://{OWNER}.github.io/{REPO}/"
for attempt in range(1, 15):
    try:
        r = requests.get(dapp_url, timeout=10)
        if r.status_code == 200:
            print(f"Verified live DApp (HTTP 200): {dapp_url}")
            break
        print(f"Attempt {attempt}: HTTP {r.status_code}")
    except Exception as e:
        print(f"Attempt {attempt}: {e}")
    time.sleep(4)

print("Publishing complete!")
