import React from "react";
import {
  Plus,
  Folder,
  ArrowUpRight,
  ChevronRight,
  Shield,
  Search,
  FileText,
  CheckCircle2,
  ClipboardCheck,
  LoaderCircle,
  ArchiveRestore,
  Trash2,
  Archive,
  Moon,
  Sun,
  Monitor,
  Check,
  Upload,
  Network,
  MessageSquare,
  History,
} from "lucide-react";
import {
  api,
  statusName,
  type Bootstrap,
  type Overview,
  type Space,
  type Doc,
  type Chat,
} from "../api";
import { PageHeader, Empty, DocumentTable, Avatar } from "../ui";
type Member = {
  id: number;
  name: string;
  role: string;
  access: { library_id: number; download: boolean }[];
};
type Props = {
  members: Member[];
  overview: Overview;
  spaceId: number;
  setMembers: (v: Member[]) => void;
  notify: (v: string) => void;
  fail: (e: unknown) => void;
};
export default function MembersPage({
  members,
  overview,
  spaceId,
  setMembers,
  notify,
  fail,
}: Props) {
  return (
    <>
      <PageHeader
        eyebrow="企业空间"
        title="成员与权限"
        description="每个人，都能在合适的范围内获取知识。"
      />
      <div className="members-list">
        {members.map((m) => (
          <div key={m.id} className="member-card">
            <div className="member-heading">
              <Avatar size={38} />
              <div>
                <strong>{m.name}</strong>
                <p>
                  {["admin", "owner"].includes(m.role)
                    ? "管理员 · 全部知识库"
                    : "查阅员 · 按知识库授权"}
                </p>
              </div>
            </div>
            {!["admin", "owner"].includes(m.role) &&
              overview.libraries.map((l) => {
                const a = m.access.find((a) => a.library_id === l.id);
                return (
                  <div className="permission-row" key={l.id}>
                    <span>
                      <Folder size={16} />
                      {l.name}
                    </span>
                    <select
                      aria-label={m.name + "的" + l.name + "权限"}
                      value={!a ? "none" : a.download ? "download" : "read"}
                      onChange={async (e) => {
                        try {
                          await api(
                            `/libraries/${l.id}/members/${m.id}`,
                            {
                              read: e.target.value !== "none",
                              download: e.target.value === "download",
                            },
                            "PATCH",
                          );
                          setMembers(await api(`/spaces/${spaceId}/members`));
                          notify("权限已更新");
                        } catch (e) {
                          fail(e);
                        }
                      }}
                    >
                      <option value="none">无权访问</option>
                      <option value="read">查阅与提问 · 使用需申请</option>
                      <option value="download">查阅、下载、复制与导出</option>
                    </select>
                  </div>
                );
              })}
          </div>
        ))}
      </div>
    </>
  );
}
