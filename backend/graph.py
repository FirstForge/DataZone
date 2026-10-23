"""Rebuildable graph projection and extraction."""

import re, hashlib
from neo4j import GraphDatabase
from backend.config import settings

graph = GraphDatabase.driver(
    settings.neo4j_url, auth=(settings.neo4j_user, settings.neo4j_password)
)


def triples(content):
    found = []
    for line in content.splitlines():
        line = line.strip().strip("- ")
        parts = [p.strip() for p in re.split(r"[｜|]", line)]
        if len(parts) == 3 and all(0 < len(p) < 50 for p in parts):
            found.append((*parts, line))
        else:
            match = re.match(
                r"^([^，。；：:]{1,24}?)(属于|围绕|拥有|负责|依赖|包含|执行|遵循)([^，。；：:]{1,30})[。；]?$",
                line,
            )
            if (
                match
                and not match[1].endswith("的")
                and not match[3].startswith("人是")
            ):
                found.append((*[p.rstrip("。；") for p in match.groups()], line))
    return list(dict.fromkeys(found))[:150]


def project(d):
    rows = []
    for a, r, b, evidence in triples(d.content):
        rows.append(
            dict(
                a=hashlib.sha256(f"{d.library_id}:{a}".encode()).hexdigest(),
                b=hashlib.sha256(f"{d.library_id}:{b}".encode()).hexdigest(),
                an=a,
                bn=b,
                kind=r,
                evidence=evidence,
            )
        )
    with graph.session() as gs:

        def write(tx):
            tx.run(
                "MATCH ()-[r:FACT {document_id:$doc}]->() DELETE r", doc=d.id
            ).consume()
            if rows:
                tx.run(
                    "UNWIND $rows AS row MERGE (a:Entity {id:row.a}) SET a.name=row.an, a.library_id=$lib MERGE (b:Entity {id:row.b}) SET b.name=row.bn, b.library_id=$lib MERGE (a)-[r:FACT {document_id:$doc,kind:row.kind}]->(b) SET r.evidence=row.evidence",
                    rows=rows,
                    doc=d.id,
                    lib=d.library_id,
                ).consume()

        gs.execute_write(write)
