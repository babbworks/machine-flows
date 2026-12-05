#!/usr/bin/env python3
"""Refresh this machine's Git observations or display shared activity reports."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import minitoml

ROOT = Path(os.environ.get("MACH_MF_ROOT", str(Path.home() / "machine-flows")))
REPORTS = ROOT / "files/project-coordination/reports"


def git(path, *args):
    try:
        p = subprocess.run(["git", "-C", str(path), *args], text=True,
                           capture_output=True, timeout=20, check=False,
                           env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
        return p.stdout if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def observe(name, config):
    path = Path.home() / config["path"]
    result = {"repo": name, "path": str(path), "worktrees": []}
    listing = git(path, "worktree", "list", "--porcelain", "-z")
    if listing is None:
        result["status"] = "unavailable"
        return result
    result["status"] = "available"
    for record in listing.split("\0\0"):
        fields = record.strip("\0").split("\0")
        if not fields or not fields[0].startswith("worktree "):
            continue
        wp = fields[0][9:]
        branch = next((f[7:].removeprefix("refs/heads/") for f in fields if f.startswith("branch ")), None)
        head = next((f[5:] for f in fields if f.startswith("HEAD ")), None)
        status = git(wp, "status", "--porcelain=v1", "-z", "--untracked-files=normal")
        entries = status.split("\0") if status is not None else []
        result["worktrees"].append({"path": wp, "branch": branch, "head": head,
                                    "dirty": (bool(status) if status is not None else None),
                                    "untracked": (any(e.startswith("?? ") for e in entries) if status is not None else None),
                                    "locked": any(f.startswith("locked") for f in fields),
                                    "prunable": any(f.startswith("prunable") for f in fields)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["refresh", "show"])
    parser.add_argument("--machine", help="machine-flows identity; defaults to the local hostname")
    args = parser.parse_args()
    if args.action == "refresh":
        machine = args.machine or os.environ.get("MACH_HOST") or os.environ.get("MACH_MACHINE") or socket.gethostname()
        if not machine or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in machine):
            parser.error("machine identity must contain only letters, numbers, hyphens and underscores")
        config = minitoml.loads((ROOT / "repos/repos.toml").read_text())
        repos = [observe(name, cfg) for name, cfg in config.get("repos", {}).items()
                 if machine in cfg.get("machines", []) and cfg.get("path")]
        report = {"schema": 1, "machine": machine, "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                  "repositories": repos}
        REPORTS.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{machine}-", dir=REPORTS)
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
                f.write("\n")
            os.replace(temporary, REPORTS / f"{machine}.json")
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        print(f"Updated {REPORTS / (machine + '.json')}: {len(repos)} registered repositories")
    else:
        files = sorted(REPORTS.glob("*.json")) if REPORTS.exists() else []
        descriptions = {}
        for file in (ROOT / "files/project-coordination/worktrees").glob("*/*.json"):
            try:
                item = json.loads(file.read_text())
                descriptions[(item["machine"], item["path"])] = item
            except (OSError, KeyError, json.JSONDecodeError):
                print(f"Warning: unreadable worktree description {file}")
        if not files:
            print("No machine reports found; run refresh on a participating machine.")
        for file in files:
            try:
                report = json.loads(file.read_text())
                print(f"\n{report['machine']} — observed {report['observed_at']} (may be stale)")
                for repo in report["repositories"]:
                    if repo["status"] != "available":
                        print(f"  {repo['repo']}: unavailable ({repo['path']})")
                        continue
                    for wt in repo["worktrees"]:
                        state = "unknown" if wt["dirty"] is None else "changed" if wt["dirty"] else "clean"
                        if wt.get("untracked"):
                            state += ", untracked"
                        print(f"  {repo['repo']}: {wt['branch'] or 'detached'} | {state} | {wt['path']}")
                        item = descriptions.get((report['machine'], wt['path']))
                        if item:
                            print(f"    {item['status']}: {item['purpose']} (updated {item['updated']})")
                        else:
                            print("    Purpose not recorded")
            except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
                print(f"  {file.name}: unreadable report ({exc})")
        activity = ROOT / "files/project-coordination/activity"
        for file in sorted(activity.glob("*.md")):
            print(f"\nDeclared activity — {file.name} (advisory; check timestamps)")
            try:
                print(file.read_text().rstrip())
            except OSError as exc:
                print(f"  Cannot read activity: {exc}")


if __name__ == "__main__":
    main()
