import React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { X, FileText, LoaderCircle, Download } from "lucide-react";
import { type Doc, statusName } from "./api";
export function Mark({ size = 20 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="600 210 340 340"
      fill="none"
      stroke="currentColor"
      strokeWidth="28"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-label="DataZone"
    >
      <path d="M634 240H787C852 240 901 291 901 367C901 443 853 510 788 510H654C627 510 620 489 636 469L796 323C806 314 810 308 799 301C795 298 792 297 787 297H634" />
      <path d="M716 458H866" />
    </svg>
  );
}
export function IconButton({
  label,
  children,
  onClick,
  active = false,
}: {
  label: string;
  children: React.ReactNode;
  onClick: () => void;
  active?: boolean;
}) {
  return (
    <button
      title={label}
      aria-label={label}
      className={"icon-button " + (active ? "active" : "")}
      onClick={onClick}
    >
      {children}
    </button>
  );
}
export function Avatar({
  ai = false,
  size = 30,
}: {
  ai?: boolean;
  size?: number;
}) {
  return (
    <img
      alt={ai ? "DataZone AI 头像" : "用户头像"}
      width={size}
      height={size}
      className="avatar"
      src={"./default-avatar-" + (ai ? "ai" : "user") + ".svg"}
    />
  );
}
export function Modal({
  open,
  onOpenChange,
  title,
  description,
  children,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="modal">
          <div className="modal-heading">
            <div>
              <Dialog.Title>{title}</Dialog.Title>
              <Dialog.Description>
                {description || "DataZone · 让知识彼此连接"}
              </Dialog.Description>
            </div>
            <Dialog.Close className="icon-button" aria-label="关闭">
              <X size={20} />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action}
    </header>
  );
}
export function Empty({
  icon,
  title,
  text,
}: {
  icon: React.ReactNode;
  title: string;
  text: string;
}) {
  return (
    <div className="empty-state">
      {icon}
      <h3>{title}</h3>
      <p>{text}</p>
    </div>
  );
}
export function DocumentTable({
  docs,
  onOpen,
  onDownload,
}: {
  docs: Doc[];
  onOpen: (id: string) => void;
  onDownload: (d: Doc) => void;
}) {
  return docs.length ? (
    <div className="document-table">
      <div className="table-heading">
        <span>名称</span>
        <span>状态</span>
        <span>提交人</span>
        <span />
      </div>
      {docs.map((d) => (
        <div className="document-row" key={d.id}>
          <button onClick={() => onOpen(d.id)}>
            <div className="file-symbol">
              <FileText size={20} />
            </div>
            <div>
              <strong>{d.title}</strong>
              <small>
                {d.kind} · {d.characters.toLocaleString()} 字
              </small>
            </div>
          </button>
          <span className={"badge " + d.status}>
            {["processing", "queued"].includes(d.status) && (
              <LoaderCircle size={12} className="spin" />
            )}
            {d.status === "ready" && <i />}
            {statusName[d.status]}
          </span>
          <span className="subtle">{d.uploader}</span>
          <IconButton
            label={d.can_download ? "导出资料" : "申请使用资料"}
            onClick={() => onDownload(d)}
          >
            <Download size={17} />
          </IconButton>
        </div>
      ))}
    </div>
  ) : (
    <Empty
      icon={<FileText size={32} />}
      title="还没有资料"
      text="添加文件、文字或网页，让这里慢慢丰富起来。"
    />
  );
}
