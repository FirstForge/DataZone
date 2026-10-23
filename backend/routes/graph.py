from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.models import Document
from backend.permissions import allowed, db
from backend.auth import current
from backend.graph import graph

router = APIRouter()


@router.get("/api/spaces/{space_id}/graph")
def get_graph(
    space_id: int,
    library_id: Optional[int] = None,
    u=Depends(current),
    s: Session = Depends(db),
):
    libs = allowed(s, u, space_id)
    ids = [l.id for l in libs]
    if library_id:
        if library_id not in ids:
            raise HTTPException(403, "没有此知识库权限")
        ids = [library_id]
    docs = s.scalars(
        select(Document).where(Document.library_id.in_(ids), Document.status == "ready")
    ).all()
    docmap = {d.id: d for d in docs}
    with graph.session() as gs:
        rows = gs.run(
            "MATCH (a:Entity)-[r:FACT]->(b:Entity) WHERE r.document_id IN $ids RETURN a.id AS a,a.name AS an,b.id AS b,b.name AS bn,r.kind AS kind,r.document_id AS doc,r.evidence AS evidence LIMIT 300",
            ids=list(docmap),
        ).data()
    nodes = {}
    edges = []
    seen = set()
    for i, r in enumerate(rows):
        key = (r["a"], r["b"], r["kind"])
        if key in seen:
            continue
        seen.add(key)
        for key, name in [("a", "an"), ("b", "bn")]:
            nodes[r[key]] = {"data": {"id": r[key], "label": r[name]}}
        edges.append(
            {
                "data": {
                    "id": str(i),
                    "source": r["a"],
                    "target": r["b"],
                    "label": r["kind"],
                    "document_id": r["doc"],
                    "title": docmap[r["doc"]].title,
                    "evidence": r["evidence"],
                }
            }
        )
    return {
        "nodes": list(nodes.values()),
        "edges": edges,
        "source_count": len(set(r["doc"] for r in rows)),
    }
