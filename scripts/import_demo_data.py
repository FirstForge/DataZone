"""Opt-in, repeatable demo corpus import through the normal authenticated upload pipeline.
Run: .venv/bin/python scripts/import_demo_data.py --apply
No existing document is overwritten, no provider API is called.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "docs" / "示例资料"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", action="store_true", help="Import into the local demo database"
    )
    args = parser.parse_args()
    entries = json.loads((CORPUS / "manifest.json").read_text())["documents"]
    if not args.apply:
        print(
            json.dumps(
                {
                    "documents": len(entries),
                    "characters": sum(
                        len((CORPUS / x["file"]).read_text()) for x in entries
                    ),
                    "action": "preview only; add --apply to import",
                },
                ensure_ascii=False,
            )
        )
        return
    report = {"created": [], "existing": [], "ready": [], "statistics": {}}
    with httpx.Client(base_url="http://127.0.0.1:18765/api", timeout=30) as c:
        state = c.get("/auth/status")
        state.raise_for_status()
        if not state.json().get("demo"):
            raise RuntimeError("此脚本仅用于显式隔离的演示环境；真实账号请使用界面导入示例文件")
        login = c.post("/auth/demo", json={"user_id": 1})
        login.raise_for_status()
        c.headers["Authorization"] = "Bearer " + login.json()["token"]
        boot = c.get("/bootstrap")
        boot.raise_for_status()
        spaces = {s["id"]: s for s in boot.json()["spaces"]}
        assert spaces[1]["kind"] == "personal" and spaces[2]["kind"] == "enterprise", (
            "Not the expected local demo spaces"
        )
        assert all(spaces[i]["role"] == "admin" for i in [1, 2]), (
            "Admin demo account required"
        )
        existing = {}
        for space in [1, 2]:
            r = c.get(f"/spaces/{space}/overview")
            r.raise_for_status()
            existing.update(
                {(d["library_id"], d["title"]): d for d in r.json()["documents"]}
            )
        for item in entries:
            raw = (CORPUS / item["file"]).read_bytes()
            content = raw.decode("utf-8")
            assert len(content) < 200000
            title = item["title"] + ".md"
            key = (item["library_id"], title)
            old = existing.get(key)
            if old:
                r = c.get("/documents/" + old["id"])
                r.raise_for_status()
                if r.json().get("content") != content:
                    raise RuntimeError(
                        f"Existing document differs; refusing to overwrite: {title}"
                    )
                if r.json()["status"] != "ready":
                    raise RuntimeError(f"Existing document is not ready: {title}")
                report["existing"].append(old["id"])
                report["ready"].append(old["id"])
                continue
            r = c.post(
                "/documents/file",
                data={"library_id": item["library_id"]},
                files={"file": (title, raw, "text/markdown")},
            )
            r.raise_for_status()
            id = r.json()["id"]
            report["created"].append(
                {
                    "id": id,
                    "title": title,
                    "library_id": item["library_id"],
                    "characters": len(content),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
        pending = {x["id"] for x in report["created"]}
        deadline = time.monotonic() + 180
        while pending and time.monotonic() < deadline:
            for id in list(pending):
                r = c.get("/documents/" + id)
                r.raise_for_status()
                d = r.json()
                if d["status"] == "failed":
                    raise RuntimeError(f"Processing failed: {d['title']}: {d['error']}")
                if d["status"] == "ready":
                    report["ready"].append(id)
                    pending.remove(id)
            if pending:
                time.sleep(0.4)
        if pending:
            raise RuntimeError(f"Processing did not finish: {pending}")
        for space in [1, 2]:
            r = c.get(f"/spaces/{space}/overview")
            r.raise_for_status()
            g = c.get(f"/spaces/{space}/graph")
            g.raise_for_status()
            docs = r.json()["documents"]
            report["statistics"][str(space)] = {
                "documents": len(docs),
                "characters": sum(d["characters"] for d in docs),
                "nodes": len(g.json()["nodes"]),
                "relations": len(g.json()["edges"]),
            }
        # Verify the restricted corpus never appears in the reader's lists or graph.
        r = c.post("/auth/demo", json={"user_id": 2})
        r.raise_for_status()
        c.headers["Authorization"] = "Bearer " + r.json()["token"]
        r = c.get("/spaces/2/overview")
        r.raise_for_status()
        assert all(d["library_id"] != 4 for d in r.json()["documents"])
        g = c.get("/spaces/2/graph")
        g.raise_for_status()
        restricted = {x["id"] for x in report["created"] if x["library_id"] == 4}
        restricted.update(existing[k]["id"] for k in existing if k[0] == 4)
        assert not any(
            e["data"]["document_id"] in restricted for e in g.json()["edges"]
        )
        report["reader_permission_check"] = "passed"
    output = ROOT / "docs" / "验收记录" / "expanded-demo-corpus.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "created": len(report["created"]),
                "unchanged": len(report["existing"]),
                "statistics": report["statistics"],
                "reader_permission_check": report["reader_permission_check"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
