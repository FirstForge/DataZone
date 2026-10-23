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
type Props = {
  overview: Overview;
  isAdmin: boolean;
  onCreate: () => void;
  onOpen: (id: number) => void;
};
export default function LibrariesPage({
  overview,
  isAdmin,
  onCreate,
  onOpen,
}: Props) {
  return (
    <>
      <PageHeader
        eyebrow="你的知识空间"
        title="知识库"
        description="让零散的资料，成为有脉络的知识。"
        action={
          isAdmin ? (
            <button className="primary" onClick={onCreate}>
              <Plus size={16} />
              新建知识库
            </button>
          ) : undefined
        }
      />
      <div className="library-grid">
        {overview.libraries.map((l) => (
          <button
            className="library-card"
            key={l.id}
            onClick={() => onOpen(l.id)}
          >
            <div className="library-card-top">
              <Folder size={27} strokeWidth={1.5} />
              <ArrowUpRight size={17} />
            </div>
            <h3>{l.name}</h3>
            <p>{l.description || "从一份资料开始积累"}</p>
            <div>
              <span>{l.count} 份资料</span>
              <span>
                进入会话
                <ChevronRight size={14} />
              </span>
            </div>
          </button>
        ))}
      </div>
      <div className="info-line">
        <Shield size={15} />
        这里只显示你有权访问的知识库。
      </div>
    </>
  );
}
