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
  libraryId: number | null;
  search: string;
  setSearch: (v: string) => void;
  setLibraryId: (v: number | null) => void;
  openUpload: () => void;
  showDoc: (id: string) => void;
  downloadDoc: (d: Doc) => void;
};
export default function FilesPage({
  overview,
  libraryId,
  search,
  setSearch,
  setLibraryId,
  openUpload,
  showDoc,
  downloadDoc,
}: Props) {
  return (
    <>
      <PageHeader
        eyebrow="知识管理"
        title="资料"
        description="每一个答案，都可以回到它的来源。"
        action={
          <button className="primary" onClick={openUpload}>
            <Plus size={16} />
            导入资料
          </button>
        }
      />
      <div className="filter-row">
        <div className="search-input">
          <Search size={16} />
          <input
            aria-label="搜索资料"
            placeholder="搜索资料名称"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          aria-label="筛选知识库"
          value={libraryId || ""}
          onChange={(e) => setLibraryId(Number(e.target.value) || null)}
        >
          <option value="">全部知识库</option>
          {overview.libraries.map((l) => (
            <option key={l.id} value={l.id}>
              {l.name}
            </option>
          ))}
        </select>
      </div>
      <DocumentTable
        docs={overview.documents.filter(
          (d) =>
            (!libraryId || d.library_id === libraryId) &&
            d.title.includes(search),
        )}
        onOpen={showDoc}
        onDownload={downloadDoc}
      />
    </>
  );
}
