import * as ContextMenu from "@radix-ui/react-context-menu";
import { Archive, Pencil, Pin, PinOff, Trash2 } from "lucide-react";
import type { Chat } from "./api";
export type ChatAction = "rename" | "pin" | "archive" | "delete";
export function ChatRow({
  chat,
  selected,
  busy,
  onOpen,
  onAction,
}: {
  chat: Chat;
  selected: boolean;
  busy: boolean;
  onOpen: () => void;
  onAction: (action: ChatAction) => void;
}) {
  return (
    <ContextMenu.Root>
      <ContextMenu.Trigger asChild>
        <div className={"chat-item chat-row " + (selected ? "selected" : "")}>
          <button
            className="chat-row-title"
            title={chat.title}
            onClick={onOpen}
          >
            {chat.pinned && <Pin size={12} />}
            <span>{chat.title}</span>
          </button>
          <button
            className="chat-archive"
            title="归档聊天"
            aria-label={"归档聊天：" + chat.title}
            disabled={busy}
            onClick={() => onAction("archive")}
          >
            <Archive size={15} />
          </button>
        </div>
      </ContextMenu.Trigger>
      <ContextMenu.Portal>
        <ContextMenu.Content
          className="menu chat-context-menu"
          collisionPadding={10}
        >
          <ContextMenu.Item disabled={busy} onSelect={() => onAction("rename")}>
            <Pencil size={17} />
            重命名
          </ContextMenu.Item>
          <ContextMenu.Item disabled={busy} onSelect={() => onAction("pin")}>
            {chat.pinned ? <PinOff size={17} /> : <Pin size={17} />}
            {chat.pinned ? "取消置顶" : "置顶"}
          </ContextMenu.Item>
          <ContextMenu.Item
            disabled={busy}
            onSelect={() => onAction("archive")}
          >
            <Archive size={17} />
            归档
          </ContextMenu.Item>
          <ContextMenu.Separator />
          <ContextMenu.Item
            disabled={busy}
            className="destructive"
            onSelect={() => onAction("delete")}
          >
            <Trash2 size={17} />
            永久删除
          </ContextMenu.Item>
        </ContextMenu.Content>
      </ContextMenu.Portal>
    </ContextMenu.Root>
  );
}
