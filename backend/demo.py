"""Explicit demo content; never called in a production instance."""

from backend.db import DB
from backend.models import Access, Chat, Document, Job, Library, Member, Space, User
from backend.permissions import uid


def seed():
    from backend.seed import SOURCES

    with DB.begin() as s:
        if s.get(User, 1):
            return
        s.add_all(
            [
                User(id=1, name="林悦", plan="Plus", settings={"theme": "dark"}),
                User(id=2, name="陈舟", plan="Free", settings={"theme": "dark"}),
            ]
        )
        s.add_all(
            [
                Space(id=1, name="我的个人空间", kind="personal"),
                Space(id=2, name="远山科技", kind="enterprise"),
            ]
        )
        s.flush()
        s.add_all(
            [
                Member(space_id=1, user_id=1, role="admin"),
                Member(space_id=2, user_id=1, role="admin"),
                Member(space_id=2, user_id=2, role="reader"),
            ]
        )
        s.add_all(
            [
                Library(
                    id=1,
                    space_id=1,
                    name="宇宙探索",
                    description="从地球出发，理解我们的太阳系",
                ),
                Library(
                    id=2,
                    space_id=2,
                    name="产品知识库",
                    description="演示 · 产品、发布与协作",
                ),
                Library(
                    id=3,
                    space_id=2,
                    name="内部制度库",
                    description="演示 · 团队日常与报销规则",
                ),
                Library(
                    id=4,
                    space_id=2,
                    name="管理层资料库",
                    description="仅管理员可见的权限验证资料",
                ),
            ]
        )
        s.flush()
        s.add_all(
            [
                Access(library_id=2, user_id=2, download=False),
                Access(library_id=3, user_id=2, download=True),
            ]
        )
        for data in SOURCES:
            d = Document(
                id=uid(),
                library_id=data["library"],
                uploader_id=1,
                title=data["title"],
                content=data["content"],
                source_url=data.get("url", ""),
                kind="网页" if data.get("url") else "文字",
                status="queued",
            )
            s.add(d)
            s.flush()
            s.add(Job(id=uid(), document_id=d.id))
        d = Document(
            id=uid(),
            library_id=2,
            uploader_id=2,
            title="客户访谈摘要 · 待审核",
            content="客户反馈｜关联｜产品上线\n客户希望在资料导入完成后收到通知。\n客户希望每个回答都能查看原始出处。",
            status="pending",
            kind="文字",
        )
        s.add(d)
        for user, space, lib, title in [
            (1, 1, 1, "地球和火星有什么不同？"),
            (1, 2, 2, "产品上线准备"),
            (1, 2, None, "跨库梳理协作流程"),
            (2, 2, 2, "了解产品发布流程"),
        ]:
            c = Chat(
                id=uid(), user_id=user, space_id=space, library_id=lib, title=title
            )
            s.add(c)
