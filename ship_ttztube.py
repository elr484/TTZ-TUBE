"""
TTZ-TUBE Automated Backend Release & CDN Purge Pipeline
Usage:
    python ship_ttztube.py "Short commit message" [optional_version]

Automatically:
1. Bumps patch SemVer (e.g. 1.16.4 -> 1.16.5) across package.json & dist/userScript.js
2. Verifies JS syntax via node --check
3. Commits & pushes main to GitHub
4. Adds the new vX.Y.Z tag (older tags are KEPT: a TV tile pinned to gh/elr484/TTZ-TUBE@vX.Y.Z needs its tag,
   and jsDelivr 'latest' already resolves to the highest X.Y.Z tag, so deleting old tags is never needed)
5. Purges jsDelivr edge cache (package.json, dist/userScript.js, dist/service.js)
6. Verifies cdn.jsdelivr.net is live on the new version before exiting!
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_PATH = os.path.join(REPO_DIR, "package.json")
US_PATH = os.path.join(REPO_DIR, "dist", "userScript.js")
NODE_EXE = r"C:\Program Files\Adobe\Adobe Creative Cloud Experience\libs\node.exe"


def run(cmd):
    res = subprocess.run(cmd, cwd=REPO_DIR, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({' '.join(cmd)}):\n{res.stderr or res.stdout}")
    return (res.stdout or "").strip()


def bump_patch(ver: str) -> str:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)$", ver.strip())
    if not m:
        raise ValueError(f"Expected clean SemVer X.Y.Z, got: {ver}")
    maj, mn, pt = int(m.group(1)), int(m.group(2)), int(m.group(3))
    # Never produce .10/.11 (loses to .9 in lexicographical sorts!) — roll .9 -> next minor .0
    if pt >= 9:
        return f"{maj}.{mn + 1}.0"
    return f"{maj}.{mn}.{pt + 1}"


def main():
    msg = sys.argv[1] if len(sys.argv) > 1 else "Update TTZ-TUBE"
    with open(PKG_PATH, "r", encoding="utf-8") as f:
        pkg = json.load(f)
    old_ver = pkg["version"]
    new_ver = sys.argv[2] if len(sys.argv) > 2 else bump_patch(old_ver)

    # 1. Sync version in package.json & dist/userScript.js
    pkg["version"] = new_ver
    with open(PKG_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(pkg, f, indent=2)
        f.write("\n")

    with open(US_PATH, "r", encoding="utf-8") as f:
        us = f.read()
    us_new, n = re.subn(r"const VER = '[^']+';", f"const VER = '{new_ver}';", us, count=1)
    if n != 1:
        raise RuntimeError("Could not update const VER in dist/userScript.js")
    with open(US_PATH, "w", encoding="utf-8", newline="") as f:
        f.write(us_new)

    # 2. Syntax check
    if os.path.exists(NODE_EXE):
        run([NODE_EXE, "--check", US_PATH])
        run([NODE_EXE, "--check", os.path.join(REPO_DIR, "dist", "service.js")])
        print(f"[PASS] JS syntax verified ({new_ver})")

    # 3. Commit & push main
    run(["git", "add", "package.json", "dist/userScript.js", "dist/service.js", "ship_ttztube.py"])
    run(["git", "commit", "-m", f"v{new_ver}: {msg}"])
    run(["git", "push", "origin", "main"])

    # 4. Add the new tag. Never delete, move or reuse tags (pinned tiles and jsDelivr depend on them).
    new_tag = f"v{new_ver}"
    if new_tag in [t.strip() for t in run(["git", "tag", "-l"]).splitlines()]:
        raise RuntimeError(f"Tag {new_tag} already exists - pick a new version, never reuse a tag")
    run(["git", "tag", "-a", new_tag, "-m", f"v{new_ver}: {msg}"])
    run(["git", "push", "origin", new_tag])
    print(f"[PASS] Pushed main + tag {new_tag}")

    # 5. Purge jsDelivr CDN cache immediately
    for sub in ("package.json", "dist/userScript.js", "dist/service.js"):
        url = f"https://purge.jsdelivr.net/gh/elr484/TTZ-TUBE/{sub}"
        urllib.request.urlopen(url, timeout=8).read()

    # 6. Confirm live CDN version
    for _ in range(5):
        raw = urllib.request.urlopen("https://cdn.jsdelivr.net/gh/elr484/TTZ-TUBE/package.json", timeout=8).read()
        live_ver = json.loads(raw.decode("utf-8")).get("version")
        if live_ver == new_ver:
            print(f"[LIVE] cdn.jsdelivr.net confirmed serving v{live_ver}!")
            return
        time.sleep(1.5)
    print(f"[WARN] Purge sent; CDN currently reporting {live_ver}")



# NOTE (TizenBrew): the TV's TizenBrew service caches each module's script in RAM by module NAME until the
# service restarts.  An unpinned tile (gh/elr484/TTZ-TUBE) therefore keeps running the old build until a full
# TV restart.  To load a new build without that, re-pin the tile to gh/elr484/TTZ-TUBE@vX.Y.Z (new name = fresh load).

if __name__ == "__main__":
    main()
