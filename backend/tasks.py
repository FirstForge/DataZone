"""Persistent task processing, usable as a separate worker process."""

import threading, logging
from datetime import datetime, timedelta
from sqlalchemy import select, or_, and_
from backend.db import DB
from backend.models import Job, Document
from backend.graph import project, graph

log = logging.getLogger("datazone.tasks")

stop_worker = threading.Event()


def worker():
    while not stop_worker.is_set():
        jid = None
        try:
            with DB.begin() as s:
                now = datetime.utcnow()
                j = s.scalar(
                    select(Job)
                    .where(
                        or_(
                            and_(Job.status == "queued", Job.available_at <= now),
                            and_(Job.status == "running", Job.lease_until < now),
                        )
                    )
                    .order_by(Job.available_at)
                    .with_for_update(skip_locked=True)
                    .limit(1)
                )
                if j:
                    jid = j.id
                    j.status = "running"
                    j.attempts += 1
                    j.lease_until = now + timedelta(minutes=2)
                    d = s.get(Document, j.document_id)
                    d.status = "processing"
            if jid:
                with DB() as s:
                    j = s.get(Job, jid)
                    d = s.get(Document, j.document_id)
                    project(d)
                with DB.begin() as s:
                    j = s.get(Job, jid)
                    j.status = "done"
                    s.get(Document, j.document_id).status = "ready"
            else:
                stop_worker.wait(0.7)
        except Exception as e:
            log.exception("资料处理失败")
            if jid:
                with DB.begin() as s:
                    j = s.get(Job, jid)
                    j.error = str(e)[:500]
                    j.status = "failed" if j.attempts >= 3 else "queued"
                    j.available_at = datetime.utcnow() + timedelta(
                        seconds=2**j.attempts
                    )
                    d = s.get(Document, j.document_id)
                    d.status = "failed" if j.status == "failed" else "queued"
                    d.error = (
                        "知识图谱服务暂不可用，请重试" if j.status == "failed" else ""
                    )
            stop_worker.wait(2)


if __name__ == "__main__":
    from backend.config import settings

    settings.validate()
    import signal

    signal.signal(signal.SIGTERM, lambda *_: stop_worker.set())
    signal.signal(signal.SIGINT, lambda *_: stop_worker.set())
    try:
        worker()
    finally:
        graph.close()
