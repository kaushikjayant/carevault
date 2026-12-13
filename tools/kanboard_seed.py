#!/usr/bin/env python3
"""Create the CareVault project board in Kanboard via JSON-RPC. Usage: KB_URL=http://127.0.0.1:8085 KB_USER=admin KB_PASS=... python3 tools/kanboard_seed.py"""
import json, os, sys, urllib.request, base64

URL = os.environ.get("KB_URL", "http://127.0.0.1:8085") + "/jsonrpc.php"
AUTH = base64.b64encode(f'{os.environ.get("KB_USER", "admin")}:{os.environ.get("KB_PASS", "admin")}'.encode()).decode()
_id = 0


def rpc(method, **params):
    global _id
    _id += 1
    req = urllib.request.Request(URL, json.dumps({"jsonrpc": "2.0", "method": method, "id": _id, "params": params}).encode(), {"Content-Type": "application/json", "Authorization": "Basic " + AUTH})
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if "error" in out:
        sys.exit(f"{method}: {out['error']}")
    return out["result"]


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stories import EPICS, COLUMNS   # noqa: E402

pid = next((p["id"] for p in rpc("getAllProjects") if p["name"] == "CareVault"), None) or rpc("createProject", name="CareVault", description="Open-source family health-records portal - backlog and delivery board")
print("project", pid)
cols = {c["title"]: c["id"] for c in rpc("getColumns", project_id=int(pid))}
for i, name in enumerate(COLUMNS):   # rename the 4 default columns, add the rest
    ids = list(cols.values())
    if i < len(ids):
        rpc("updateColumn", column_id=int(ids[i]), title=name)
    else:
        rpc("addColumn", project_id=int(pid), title=name)
cols = {c["title"]: int(c["id"]) for c in rpc("getColumns", project_id=int(pid))}
lanes = {s["name"]: int(s["id"]) for s in rpc("getAllSwimlanes", project_id=int(pid))}
n = 0
for epic, stories in EPICS.items():
    if epic not in lanes:
        rpc("addSwimlane", project_id=int(pid), name=epic)
    lane = next(int(s["id"]) for s in rpc("getAllSwimlanes", project_id=int(pid)) if s["name"] == epic)
    have = {t["title"] for t in rpc("getAllTasks", project_id=int(pid), status_id=1)} | {t["title"] for t in rpc("getAllTasks", project_id=int(pid), status_id=0)}
    for title, status, pts, body, tags in stories:
        if title in have:
            continue
        tid = rpc("createTask", title=title, project_id=int(pid), column_id=cols[status], swimlane_id=lane, description=body, score=pts, tags=tags)
        if not tid:
            sys.exit(f"could not create: {title}")
        n += 1
print("created", n, "stories")
