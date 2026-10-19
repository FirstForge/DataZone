import React, { useEffect, useRef, useState, FormEvent } from "react";
import { createRoot } from "react-dom/client";
import * as Dialog from "@radix-ui/react-dialog";
import * as Dropdown from "@radix-ui/react-dropdown-menu";
import {
  Home,
  BookOpen,
  Network,
  ClipboardCheck,
  MoreHorizontal,
  SquarePen,
  Search,
  Plus,
  ChevronDown,
  ChevronRight,
  Upload,
  ArrowUp,
  FileText,
  Globe,
  X,
  Settings,
  LifeBuoy,
  LogOut,
  ArrowLeft,
  Check,
  Folder,
  Copy,
  Download,
  UserRound,
  Palette,
  Bell,
  Shield,
  Users,
  History,
  ArrowUpRight,
  LoaderCircle,
  CheckCircle2,
  AlertCircle,
  Paperclip,
  Link,
  AlignLeft,
  RefreshCw,
  Monitor,
  Sun,
  Moon,
  Command,
  MessageSquare,
  KeyRound,
  ExternalLink,
  Archive,
  ArchiveRestore,
  Trash2,
} from "lucide-react";
import {
  api,
  login,
  API,
  Space,
  Chat,
  Doc,
  Overview,
  Bootstrap,
  Thread,
  statusName,
} from "./api";
import { KnowledgeGraph, Fact } from "./Graph";
import "./styles.css";
import ModelSettings from "./ModelSettings";
import ModelPicker, { type ModelChoice } from "./ModelPicker";
import SearchSettings, { type SearchStatus } from "./SearchSettings";
import { ChatRow, type ChatAction } from "./ChatRow";
type View =
  | "chat"
  | "libraries"
  | "files"
  | "graph"
  | "review"
  | "members"
  | "settings"
  | "help";
const empty: Overview = { libraries: [], documents: [], chats: [], pending: 0 };
function Mark({ size = 20 }: { size?: number }) {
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
function IconButton({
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
function Avatar({ ai = false, size = 30 }: { ai?: boolean; size?: number }) {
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
function Modal({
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
function App() {
  const [boot, setBoot] = useState<Bootstrap | null>(null),
    [loading, setLoading] = useState(true),
    [spaceId, setSpaceId] = useState(1),
    [overview, setOverview] = useState<Overview>(empty),
    [view, setView] = useState<View>("chat"),
    [libraryId, setLibraryId] = useState<number | null>(1),
    [thread, setThread] = useState<Thread | null>(null),
    [question, setQuestion] = useState(""),
    [asking, setAsking] = useState(false),
    [uploadOpen, setUploadOpen] = useState(false),
    [uploadTab, setUploadTab] = useState("file"),
    [uploadLib, setUploadLib] = useState(1),
    [uploadTitle, setUploadTitle] = useState(""),
    [uploadContent, setUploadContent] = useState(""),
    [webUrl, setWebUrl] = useState(""),
    [questionModel, setQuestionModel] = useState<ModelChoice | null>(null),
    [webSearch, setWebSearch] = useState(false),
    [searchStatus, setSearchStatus] = useState<SearchStatus | null>(null),
    [searchConfigVersion, setSearchConfigVersion] = useState(0),
    [inlineLibrary, setInlineLibrary] = useState(false),
    [inlineLibraryName, setInlineLibraryName] = useState(""),
    [creatingLibrary, setCreatingLibrary] = useState(false),
    [uploading, setUploading] = useState(false),
    [notice, setNotice] = useState(""),
    [error, setError] = useState(""),
    [document, setDocument] = useState<Doc | null>(null),
    [fact, setFact] = useState<Fact | null>(null),
    [newLibrary, setNewLibrary] = useState(false),
    [libraryName, setLibraryName] = useState(""),
    [search, setSearch] = useState(""),
    [searchOpen, setSearchOpen] = useState(false),
    [settingTab, setSettingTab] = useState("general"),
    [sidebarWidth, setSidebarWidth] = useState(() =>
      Math.max(
        180,
        Math.min(
          420,
          Number(localStorage.getItem("datazone-sidebar-width")) || 204,
        ),
      ),
    ),
    [archivedChats, setArchivedChats] = useState<Chat[]>([]),
    [archivesVersion, setArchivesVersion] = useState(0),
    [archiveLoading, setArchiveLoading] = useState(false),
    [archiveError, setArchiveError] = useState(""),
    [chatBusy, setChatBusy] = useState<Set<string>>(() => new Set()),
    [renameChat, setRenameChat] = useState<Chat | null>(null),
    [renameTitle, setRenameTitle] = useState(""),
    [deleteChat, setDeleteChat] = useState<Chat | null>(null),
    [theme, setTheme] = useState(
      localStorage.getItem("datazone-theme") || "dark",
    ),
    [name, setName] = useState(""),
    [notifications, setNotifications] = useState(true),
    [sendShortcut, setSendShortcut] = useState("enter"),
    [defaultScope, setDefaultScope] = useState("current"),
    [restoreSession, setRestoreSession] = useState(true),
    [requests, setRequests] = useState<
      {
        id: string;
        title: string;
        user: string;
        reason: string;
        status: string;
      }[]
    >([]),
    [members, setMembers] = useState<
      {
        id: number;
        name: string;
        role: string;
        access: { library_id: number; download: boolean }[];
      }[]
    >([]),
    [audit, setAudit] = useState<
      { id: string; action: string; name: string; created: string }[]
    >([]),
    [reviewTab, setReviewTab] = useState("documents"),
    [health, setHealth] = useState(false),
    [graphVersion, setGraphVersion] = useState(0);
  const scroll = useRef<HTMLDivElement>(null),
    fileInput = useRef<HTMLInputElement>(null),
    chatRequest = useRef(0),
    chatOperations = useRef(new Set<string>()),
    creatingChat = useRef(false),
    graphSignature = useRef("");
  const space = boot?.spaces.find((s) => s.id === spaceId),
    isAdmin = space?.role === "admin";
  const currentLibrary = overview.libraries.find((l) => l.id === libraryId);
  const notify = (text: string) => {
    setNotice(text);
    setTimeout(() => setNotice(""), 4000);
  };
  function fail(e: unknown) {
    setError(e instanceof Error ? e.message : "操作失败，请重试");
  }
  async function refresh(id = spaceId) {
    const data = await api<Overview>(`/spaces/${id}/overview`);
    setOverview(data);
    return data;
  }
  async function openChat(id: string) {
    const seq = ++chatRequest.current;
    try {
      const c = await api<Thread>("/chats/" + id);
      if (seq !== chatRequest.current) return;
      setThread(c);
      setLibraryId(c.library_id);
      setView("chat");
    } catch (e) {
      fail(e);
    }
  }
  async function initialize(userId?: number) {
    setLoading(true);
    setError("");
    try {
      if (userId || !localStorage.getItem("datazone-session"))
        await login(userId || 1);
      const b = await api<Bootstrap>("/bootstrap");
      setBoot(b);
      setName(b.user.name);
      setTheme(b.user.settings.theme || "dark");
      setNotifications(b.user.settings.notifications !== false);
      setSendShortcut(b.user.settings.send_shortcut || "enter");
      setDefaultScope(b.user.settings.default_scope || "current");
      setRestoreSession(b.user.settings.restore_session !== false);
      const id = b.spaces[0].id;
      setSpaceId(id);
      const data = await refresh(id);
      setLibraryId(
        b.user.settings.default_scope === "global"
          ? null
          : data.libraries[0]?.id || null,
      );
      if (b.user.settings.restore_session !== false && data.chats[0])
        await openChat(data.chats[0].id);
      else setThread(null);
      api("/health")
        .then(() => setHealth(true))
        .catch(() => setHealth(false));
    } catch (e) {
      fail(e);
      localStorage.removeItem("datazone-session");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    initialize();
  }, []);
  useEffect(() => {
    const effective =
      theme === "system"
        ? matchMedia("(prefers-color-scheme: dark)").matches
          ? "dark"
          : "light"
        : theme;
    window.document.documentElement.dataset.theme = effective;
    localStorage.setItem("datazone-theme", theme);
    setGraphVersion((v) => v + 1);
  }, [theme]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setSearchOpen(true);
      }
      if ((e.metaKey || e.ctrlKey) && e.key === ",") {
        e.preventDefault();
        setView("settings");
        setSettingTab("general");
      }
      if (e.key === "Escape") setError("");
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  useEffect(() => {
    scroll.current?.scrollTo({
      top: scroll.current.scrollHeight,
      behavior: "auto",
    });
  }, [thread, asking]);
  useEffect(() => {
    if (!boot) return;
    const t = setInterval(
      () =>
        refresh()
          .then((d) => {
            const sig = d.documents.map((x) => x.id + x.status).join("|");
            if (graphSignature.current !== sig) {
              graphSignature.current = sig;
              setGraphVersion((v) => v + 1);
            }
          })
          .catch(() => {}),
      8000,
    );
    return () => clearInterval(t);
  }, [spaceId, boot?.user.id]);
  useEffect(() => {
    if (!boot) return;
    if (view === "review")
      api<typeof requests>(`/spaces/${spaceId}/requests`)
        .then(setRequests)
        .catch(fail);
    if (view === "members")
      api<typeof members>(`/spaces/${spaceId}/members`)
        .then(setMembers)
        .catch(fail);
    if (view === "settings" && settingTab === "audit")
      api<typeof audit>(`/spaces/${spaceId}/audit`).then(setAudit).catch(fail);
  }, [view, spaceId, settingTab, overview.pending]);
  useEffect(() => {
    setQuestionModel(null);
    setWebSearch(false);
    setSearchStatus(null);
  }, [spaceId, boot?.user.id]);
  useEffect(() => {
    if (!boot) return;
    let alive = true;
    api<SearchStatus>(`/spaces/${spaceId}/search-settings`)
      .then((d) => {
        if (alive) {
          setSearchStatus(d);
          if (!d.enabled || !d.allowed) setWebSearch(false);
        }
      })
      .catch(() => {
        if (alive) {
          setSearchStatus(null);
          setWebSearch(false);
        }
      });
    return () => {
      alive = false;
    };
  }, [spaceId, boot?.user.id, searchConfigVersion]);
  async function switchSpace(s: Space) {
    chatRequest.current++;
    setThread(null);
    setSpaceId(s.id);
    setView("chat");
    setSearch("");
    try {
      const d = await refresh(s.id);
      setLibraryId(d.libraries[0]?.id || null);
      if (d.chats[0]) await openChat(d.chats[0].id);
    } catch (e) {
      fail(e);
    }
  }
  async function newChat(
    lib: number | null = boot?.user.settings.default_scope === "global"
      ? null
      : libraryId,
  ) {
    if (creatingChat.current) return;
    creatingChat.current = true;
    try {
      const c = await api<{ id: string }>(
        `/spaces/${spaceId}/chats`,
        { library_id: lib },
        "POST",
      );
      await refresh();
      await openChat(c.id);
    } catch (e) {
      fail(e);
    } finally {
      creatingChat.current = false;
    }
  }
  async function ask(e?: FormEvent, q = question) {
    e?.preventDefault();
    if (!q.trim() || asking) return;
    if (!overview.model?.configured && !questionModel) {
      setQuestion(q);
      setView("settings");
      setSettingTab("models");
      notify(
        isAdmin ? "请先选择并启用一个问答模型" : "请联系空间管理员配置问答模型",
      );
      return;
    }
    const request = chatRequest.current;
    setAsking(true);
    setQuestion("");
    setError("");
    try {
      let id = thread?.id;
      if (!id) {
        const c = await api<{ id: string }>(
          `/spaces/${spaceId}/chats`,
          { library_id: libraryId },
          "POST",
        );
        if (request !== chatRequest.current) return;
        id = c.id;
        setThread({ id, title: "新会话", library_id: libraryId, messages: [] });
      }
      const result = await api<Thread>(
        `/chats/${id}/messages`,
        {
          question: q,
          profile_id: questionModel?.profile_id,
          model: questionModel?.model,
          web_search: webSearch,
        },
        "POST",
      );
      if (request !== chatRequest.current) return;
      setThread(result);
      await refresh();
    } catch (e) {
      if (request !== chatRequest.current) return;
      setQuestion(q);
      fail(e);
    } finally {
      setAsking(false);
    }
  }
  const liveContext = useRef("");
  liveContext.current = `${boot?.user.id}:${spaceId}`;
  useEffect(() => {
    localStorage.setItem("datazone-sidebar-width", String(sidebarWidth));
  }, [sidebarWidth]);
  useEffect(() => {
    let alive = true;
    setArchivedChats([]);
    setArchiveError("");
    if (view !== "settings" || settingTab !== "archives") return;
    setArchiveLoading(true);
    api<Chat[]>(`/spaces/${spaceId}/archived-chats`)
      .then((d) => {
        if (alive) setArchivedChats(d);
      })
      .catch((e) => {
        if (alive) setArchiveError(e.message);
      })
      .finally(() => {
        if (alive) setArchiveLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [view, settingTab, spaceId, boot?.user.id, archivesVersion]);
  async function changeChat(
    c: Chat,
    changes?: { title?: string; pinned?: boolean; archived?: boolean },
    permanent = false,
  ) {
    if (chatOperations.current.has(c.id)) return;
    chatOperations.current.add(c.id);
    const scope = liveContext.current;
    setChatBusy(new Set(chatOperations.current));
    try {
      const updated = await api<Chat>(
        "/chats/" + c.id,
        permanent ? undefined : changes,
        permanent ? "DELETE" : "PATCH",
      );
      if (liveContext.current !== scope) return;
      if (permanent || changes?.archived) {
        chatRequest.current++;
        setThread((t) => (t?.id === c.id ? null : t));
        if (thread?.id === c.id) {
          setQuestion("");
        }
      } else setThread((t) => (t?.id === c.id ? { ...t, ...updated } : t));
      await refresh();
      setArchivesVersion((v) => v + 1);
      setRenameChat(null);
      setDeleteChat(null);
      notify(
        permanent
          ? "聊天已永久删除"
          : changes?.archived === true
            ? "聊天已归档，可在设置中恢复"
            : changes?.archived === false
              ? "聊天已恢复"
              : changes?.title
                ? "会话已重命名"
                : changes?.pinned
                  ? "会话已置顶"
                  : "已取消置顶",
      );
    } catch (e) {
      fail(e);
    } finally {
      chatOperations.current.delete(c.id);
      setChatBusy(new Set(chatOperations.current));
    }
  }
  function chatAction(c: Chat, action: ChatAction) {
    if (action === "rename") {
      setRenameChat(c);
      setRenameTitle(c.title);
    } else if (action === "delete") setDeleteChat(c);
    else
      changeChat(
        c,
        action === "archive" ? { archived: true } : { pinned: !c.pinned },
      );
  }
  function renderChat(c: Chat) {
    return (
      <ChatRow
        key={c.id}
        chat={c}
        selected={thread?.id === c.id && view === "chat"}
        busy={chatBusy.has(c.id)}
        onOpen={() => openChat(c.id)}
        onAction={(a) => chatAction(c, a)}
      />
    );
  }
  async function showDoc(id: string) {
    try {
      setDocument(await api<Doc>("/documents/" + id));
    } catch (e) {
      fail(e);
    }
  }
  function openUpload() {
    setUploadLib(libraryId || overview.libraries[0]?.id);
    setUploadOpen(true);
  }
  async function importContent(file?: File) {
    setUploading(true);
    try {
      let result: Doc;
      if (file) {
        const fd = new FormData();
        fd.append("library_id", String(uploadLib));
        fd.append("file", file);
        result = await api<Doc>("/documents/file", fd, "POST");
      } else if (uploadTab === "web") {
        result = await api<Doc>(
          "/documents/web",
          { library_id: uploadLib, url: webUrl },
          "POST",
        );
      } else
        result = await api<Doc>(
          "/documents/text",
          { library_id: uploadLib, title: uploadTitle, content: uploadContent },
          "POST",
        );
      setUploadOpen(false);
      setUploadTitle("");
      setUploadContent("");
      setWebUrl("");
      await refresh();
      setGraphVersion((v) => v + 1);
      notify(
        result.status === "pending"
          ? "已提交，等待管理员审核"
          : "资料已导入，正在整理知识关系",
      );
    } catch (e) {
      fail(e);
    } finally {
      setUploading(false);
    }
  }
  async function decision(id: string, approve: boolean, type = "documents") {
    try {
      await api(`/${type}/${id}/review`, { approve }, "POST");
      await refresh();
      setRequests(await api(`/spaces/${spaceId}/requests`));
      notify(approve ? "已通过审核" : "已拒绝");
      setGraphVersion((v) => v + 1);
    } catch (e) {
      fail(e);
    }
  }
  async function saveSettings() {
    try {
      const changes =
        settingTab === "profile"
          ? { name }
          : settingTab === "general"
            ? {
                send_shortcut: sendShortcut as "enter" | "mod_enter",
                default_scope: defaultScope as "current" | "global",
                restore_session: restoreSession,
              }
            : settingTab === "appearance"
              ? { theme }
              : { notifications };
      await api("/settings", changes, "PATCH");
      const { name: savedName, ...preferences } = changes as Partial<
        Bootstrap["user"]["settings"]
      > & { name?: string };
      setBoot((b) =>
        b
          ? {
              ...b,
              user: {
                ...b.user,
                ...(savedName ? { name: savedName } : {}),
                settings: { ...b.user.settings, ...preferences },
              },
            }
          : b,
      );
      notify("设置已保存");
    } catch (e) {
      fail(e);
    }
  }
  async function downloadDoc(d: Doc) {
    try {
      if (!d.can_download) {
        await api(
          "/documents/" + d.id + "/request",
          { reason: "申请下载和导出资料，用于工作参考" },
          "POST",
        );
        notify("申请已发送给管理员");
        return;
      }
      const res = await fetch(API + "/documents/" + d.id + "/download", {
        headers: {
          Authorization: "Bearer " + localStorage.getItem("datazone-session"),
        },
      });
      if (!res.ok) throw new Error("下载权限已变化，请刷新后重试");
      const url = URL.createObjectURL(await res.blob());
      const a = window.document.createElement("a");
      a.href = url;
      a.download = d.has_original ? d.title : d.title + ".txt";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      fail(e);
    }
  }
  async function copyMessage(m: Thread["messages"][number]) {
    try {
      for (const cit of m.citations) {
        if (cit.kind === "web") continue;
        const d = await api<Doc>("/documents/" + cit.id);
        if (!d.can_download) {
          await api(
            "/documents/" + d.id + "/request",
            { reason: "申请复制与导出回答引用内容" },
            "POST",
          );
          notify("此回答需要授权，已提交申请");
          return;
        }
      }
      await navigator.clipboard.writeText(m.content);
      notify("已复制回答");
    } catch (e) {
      fail(e);
    }
  }
  const nav = [
    { id: "chat", label: "会话", icon: Home },
    { id: "libraries", label: "知识库", icon: BookOpen },
    { id: "graph", label: "知识图谱", icon: Network },
    {
      id: "review",
      label: isAdmin ? "审核与申请" : "我的提交",
      icon: ClipboardCheck,
    },
  ] as const;
  const settingsItems = [
    { id: "general", label: "常规", icon: Settings },
    { id: "profile", label: "个人资料", icon: UserRound },
    { id: "appearance", label: "外观", icon: Palette },
    { id: "models", label: "模型与 API", icon: KeyRound },
    { id: "web-search", label: "联网搜索", icon: Globe },
    { id: "notifications", label: "通知", icon: Bell },
    { id: "archives", label: "已归档聊天", icon: Archive },
    { id: "plan", label: "会员与用量", icon: KeyRound },
    { id: "help", label: "帮助", icon: LifeBuoy },
    ...(isAdmin ? [{ id: "audit", label: "操作记录", icon: History }] : []),
  ];
  if (loading)
    return (
      <div className="launch">
        <Mark size={54} />
        <h1>DataZone</h1>
        <p>
          <LoaderCircle className="spin" size={16} />
          正在连接你的知识空间
        </p>
      </div>
    );
  if (!boot)
    return (
      <div className="launch">
        <Mark size={54} />
        <h1>DataZone</h1>
        <p>{error || "本地服务暂未连接"}</p>
        <button className="primary" onClick={() => initialize(1)}>
          重新连接
        </button>
      </div>
    );
  return (
    <>
      <div className="titlebar">
        <span className="window-drag" />
        <span className="title-brand">
          <Mark size={16} />
          DataZone
        </span>
        <span className="local-state">
          <i className={health ? "connected" : ""} />
          本地空间
        </span>
      </div>
      <div className="app-shell">
        <nav className="rail" aria-label="功能导航">
          <div className="rail-top">
            {nav.map((n) => (
              <IconButton
                key={n.id}
                label={n.label}
                active={view === n.id}
                onClick={() => setView(n.id)}
              >
                <n.icon size={20} />
                {n.id === "review" && overview.pending > 0 && (
                  <i className="dot" />
                )}
              </IconButton>
            ))}
            <Dropdown.Root>
              <Dropdown.Trigger
                className={
                  "icon-button " +
                  (["files", "members", "settings"].includes(view)
                    ? "active"
                    : "")
                }
                aria-label="更多功能"
              >
                <MoreHorizontal size={20} />
              </Dropdown.Trigger>
              <Dropdown.Portal>
                <Dropdown.Content className="menu" side="right" sideOffset={12}>
                  <Dropdown.Item onSelect={() => setView("files")}>
                    <FileText size={17} />
                    全部资料
                  </Dropdown.Item>
                  {isAdmin && (
                    <Dropdown.Item onSelect={() => setView("members")}>
                      <Users size={17} />
                      成员与权限
                    </Dropdown.Item>
                  )}
                  <Dropdown.Item
                    onSelect={() => {
                      setView("settings");
                      setSettingTab("general");
                    }}
                  >
                    <Settings size={17} />
                    设置
                  </Dropdown.Item>
                </Dropdown.Content>
              </Dropdown.Portal>
            </Dropdown.Root>
          </div>
          <Dropdown.Root>
            <Dropdown.Trigger className="account-trigger" aria-label="用户菜单">
              <Avatar size={32} />
            </Dropdown.Trigger>
            <Dropdown.Portal>
              <Dropdown.Content
                className="menu account-menu"
                side="right"
                align="end"
                sideOffset={12}
              >
                <div className="account-summary">
                  <Avatar size={40} />
                  <div>
                    <strong>{boot.user.name}</strong>
                    <span>{boot.user.plan}</span>
                  </div>
                </div>
                <Dropdown.Separator />
                <Dropdown.Item
                  onSelect={() => {
                    setView("settings");
                    setSettingTab("general");
                  }}
                >
                  <Settings size={18} />
                  设置<span className="shortcut">⌘ ,</span>
                </Dropdown.Item>
                <Dropdown.Item
                  onSelect={() => {
                    setView("settings");
                    setSettingTab("help");
                  }}
                >
                  <LifeBuoy size={18} />
                  帮助
                  <ChevronRight size={15} className="push" />
                </Dropdown.Item>
                <Dropdown.Separator />
                <Dropdown.Label>本地演示 · 切换身份</Dropdown.Label>
                <Dropdown.Item onSelect={() => initialize(1)}>
                  <Shield size={17} />
                  林悦 · 管理员
                  {boot.user.id === 1 && <Check size={15} className="push" />}
                </Dropdown.Item>
                <Dropdown.Item onSelect={() => initialize(2)}>
                  <UserRound size={17} />
                  陈舟 · 查阅员
                  {boot.user.id === 2 && <Check size={15} className="push" />}
                </Dropdown.Item>
                <Dropdown.Separator />
                <Dropdown.Item
                  onSelect={async () => {
                    await api("/auth/logout", {}, "POST");
                    localStorage.removeItem("datazone-session");
                    setBoot(null);
                    setError("你已退出。点击重新连接进入本地演示。");
                  }}
                >
                  <LogOut size={18} />
                  退出登录
                </Dropdown.Item>
              </Dropdown.Content>
            </Dropdown.Portal>
          </Dropdown.Root>
        </nav>
        <aside
          className="sidebar"
          style={{
            width: `min(${sidebarWidth}px, max(180px, calc(100vw - 580px)))`,
          }}
        >
          {view === "settings" ? (
            <>
              <h2 className="sidebar-title">设置</h2>
              <button className="back-button" onClick={() => setView("chat")}>
                <ArrowLeft size={16} />
                返回会话
              </button>
              <span className="section-label">个人</span>
              {settingsItems.map((item) => (
                <button
                  key={item.id}
                  className={
                    "setting-nav " + (settingTab === item.id ? "selected" : "")
                  }
                  onClick={() => setSettingTab(item.id)}
                >
                  <item.icon size={17} />
                  {item.label}
                </button>
              ))}
              <div className="sidebar-bottom settings-footer">
                <Mark size={15} />
                <span>DataZone 0.1.0</span>
              </div>
            </>
          ) : (
            <>
              <div className="space-header">
                <Dropdown.Root>
                  <Dropdown.Trigger className="space-trigger">
                    {space?.name}
                    <ChevronDown size={13} />
                  </Dropdown.Trigger>
                  <Dropdown.Portal>
                    <Dropdown.Content className="menu" sideOffset={8}>
                      {boot.spaces.map((s) => (
                        <Dropdown.Item
                          key={s.id}
                          onSelect={() => switchSpace(s)}
                        >
                          {s.kind === "enterprise" ? (
                            <Users size={17} />
                          ) : (
                            <UserRound size={17} />
                          )}
                          <div>
                            {s.name}
                            <small>
                              {s.role === "admin" ? "管理员" : "查阅员"}
                            </small>
                          </div>
                          {s.id === spaceId && (
                            <Check size={15} className="push" />
                          )}
                        </Dropdown.Item>
                      ))}
                    </Dropdown.Content>
                  </Dropdown.Portal>
                </Dropdown.Root>
                <IconButton
                  label="搜索资料和会话 ⌘K"
                  onClick={() => setSearchOpen(true)}
                >
                  <Search size={17} />
                </IconButton>
              </div>
              <button className="new-chat" onClick={() => newChat()}>
                <SquarePen size={18} />
                新会话
              </button>
              <div className="sidebar-scroll">
                <div className="section-header">
                  <span>知识库</span>
                  {isAdmin && (
                    <IconButton
                      label="新建知识库"
                      onClick={() => setNewLibrary(true)}
                    >
                      <Plus size={16} />
                    </IconButton>
                  )}
                </div>
                {overview.libraries.map((lib) => (
                  <div className="library-section" key={lib.id}>
                    <div className="library-row">
                      <button
                        onClick={() => {
                          setLibraryId(lib.id);
                          setThread(null);
                          setView("chat");
                        }}
                        className={
                          libraryId === lib.id ? "current-library" : ""
                        }
                      >
                        <Folder size={17} />
                        <span>{lib.name}</span>
                      </button>
                      <IconButton
                        label={"在" + lib.name + "新建会话"}
                        onClick={() => newChat(lib.id)}
                      >
                        <Plus size={14} />
                      </IconButton>
                    </div>
                    {overview.chats
                      .filter((c) => c.library_id === lib.id)
                      .map(renderChat)}
                  </div>
                ))}
                <div className="section-header global-section">
                  <span>全局会话</span>
                  <IconButton
                    label="新建全局会话"
                    onClick={() => newChat(null)}
                  >
                    <Plus size={16} />
                  </IconButton>
                </div>
                {overview.chats
                  .filter((c) => c.library_id === null)
                  .map(renderChat)}
                <button
                  className="quiet-link"
                  onClick={() => setSearchOpen(true)}
                >
                  查看全部会话
                </button>
              </div>
              <div className="sidebar-bottom">
                <i className={health ? "status-dot connected" : "status-dot"} />
                <span>
                  {space?.kind === "enterprise"
                    ? isAdmin
                      ? "企业管理员"
                      : "企业查阅员"
                    : "个人知识空间"}
                </span>
                <span className="push">
                  {
                    overview.documents.filter((d) => d.status === "ready")
                      .length
                  }{" "}
                  份资料
                </span>
              </div>
            </>
          )}
          <div
            className="sidebar-resizer"
            role="separator"
            aria-label="调整会话侧栏宽度"
            aria-orientation="vertical"
            aria-valuemin={180}
            aria-valuemax={420}
            aria-valuenow={sidebarWidth}
            tabIndex={0}
            onPointerDown={(e) => {
              e.preventDefault();
              e.currentTarget.setPointerCapture(e.pointerId);
            }}
            onPointerMove={(e) => {
              if (e.currentTarget.hasPointerCapture(e.pointerId)) {
                const left =
                  e.currentTarget.parentElement!.getBoundingClientRect().left;
                setSidebarWidth(
                  Math.max(
                    180,
                    Math.min(420, window.innerWidth - 580, e.clientX - left),
                  ),
                );
              }
            }}
            onPointerUp={(e) => {
              if (e.currentTarget.hasPointerCapture(e.pointerId))
                e.currentTarget.releasePointerCapture(e.pointerId);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
                e.preventDefault();
                setSidebarWidth((w) =>
                  Math.max(
                    180,
                    Math.min(420, w + (e.key === "ArrowRight" ? 12 : -12)),
                  ),
                );
              }
            }}
            onDoubleClick={() => setSidebarWidth(204)}
          />
        </aside>
        <main
          className={"workspace " + (view === "chat" ? "chat-workspace" : "")}
        >
          {view === "chat" ? (
            <>
              <section className="conversation">
                <header className="conversation-header">
                  <span>
                    {thread?.title === "新会话"
                      ? currentLibrary?.name || "全局新会话"
                      : thread?.title || currentLibrary?.name || "全局会话"}
                  </span>
                  <Dropdown.Root>
                    <Dropdown.Trigger
                      className="icon-button"
                      aria-label="会话选项"
                    >
                      <MoreHorizontal size={19} />
                    </Dropdown.Trigger>
                    <Dropdown.Portal>
                      <Dropdown.Content className="menu" align="end">
                        <Dropdown.Item onSelect={() => newChat(libraryId)}>
                          <SquarePen size={16} />
                          新建会话
                        </Dropdown.Item>
                        <Dropdown.Item
                          onSelect={() => {
                            setView("files");
                          }}
                        >
                          <FileText size={16} />
                          查看资料来源
                        </Dropdown.Item>
                      </Dropdown.Content>
                    </Dropdown.Portal>
                  </Dropdown.Root>
                </header>
                <div className="messages" ref={scroll}>
                  {!thread?.messages.length && !asking ? (
                    <div className="welcome">
                      <Mark size={46} />
                      <h1>让知识，彼此连接。</h1>
                      <p>从你的资料里，找到下一个答案。</p>
                      <div className="suggestions">
                        {(spaceId === 1
                          ? [
                              "地球和火星有什么不同？",
                              "月球与地球是什么关系？",
                              "火星有哪些卫星？",
                            ]
                          : [
                              "产品上线前需要准备什么？",
                              "发布出现异常该怎么办？",
                              "差旅报销需要哪些材料？",
                            ]
                        ).map((q) => (
                          <button key={q} onClick={() => ask(undefined, q)}>
                            {q}
                            <ArrowUpRight size={15} />
                          </button>
                        ))}
                      </div>
                      <span className="mode-note">
                        {overview.model?.configured
                          ? "已连接语言模型"
                          : "连接模型后，即可基于知识库提问"}
                      </span>
                    </div>
                  ) : (
                    thread?.messages.map((m) => (
                      <div key={m.id} className={"message " + m.role}>
                        {m.role === "assistant" && <Avatar ai size={30} />}
                        <div className="message-content">
                          <div
                            className={
                              m.role === "user" ? "user-bubble" : "answer-text"
                            }
                          >
                            {m.content}
                          </div>
                          {m.role === "assistant" && (
                            <>
                              <div className="citations">
                                {m.citations.map((c, i) => (
                                  <button
                                    key={c.id}
                                    onClick={() =>
                                      c.kind === "web"
                                        ? window.open(
                                            c.source_url,
                                            "_blank",
                                            "noopener,noreferrer",
                                          )
                                        : showDoc(c.id)
                                    }
                                  >
                                    {c.kind === "web" ? (
                                      <Globe size={13} />
                                    ) : (
                                      <FileText size={13} />
                                    )}
                                    <span>
                                      {c.kind === "web" ? "网页 · " : ""}
                                      {i + 1}.{" "}
                                      {c.title.replace(" · 演示资料", "")}
                                    </span>
                                  </button>
                                ))}
                              </div>
                              <div className="answer-actions">
                                <span>
                                  {m.mode === "model"
                                    ? m.model_label || "AI 回答"
                                    : "旧版资料摘录 · 非 AI 回答"}
                                </span>
                                <IconButton
                                  label="复制回答"
                                  onClick={() => copyMessage(m)}
                                >
                                  <Copy size={14} />
                                </IconButton>
                              </div>
                            </>
                          )}
                        </div>
                        {m.role === "user" && <Avatar size={30} />}
                      </div>
                    ))
                  )}
                  {asking && (
                    <div className="message assistant">
                      <Avatar ai />
                      <div className="thinking">
                        <LoaderCircle size={16} className="spin" />
                        正在查找有依据的内容…
                      </div>
                    </div>
                  )}
                </div>
                <form className="composer" onSubmit={ask}>
                  <textarea
                    aria-label="输入问题"
                    placeholder="从资料中开始一个问题…"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    onKeyDown={(e) => {
                      if (
                        e.key === "Enter" &&
                        (boot.user.settings.send_shortcut === "mod_enter"
                          ? e.metaKey || e.ctrlKey
                          : !e.shiftKey) &&
                        !e.nativeEvent.isComposing
                      ) {
                        e.preventDefault();
                        ask();
                      }
                    }}
                    rows={2}
                  />
                  <div className="composer-toolbar">
                    <IconButton label="添加资料" onClick={openUpload}>
                      <Plus size={19} />
                    </IconButton>
                    <Dropdown.Root>
                      <Dropdown.Trigger className="scope-trigger">
                        {currentLibrary?.name || "全部有权知识库"}
                        <ChevronDown size={11} />
                      </Dropdown.Trigger>
                      <Dropdown.Portal>
                        <Dropdown.Content
                          className="menu"
                          side="top"
                          sideOffset={10}
                        >
                          <Dropdown.Label>为新会话选择知识范围</Dropdown.Label>
                          <Dropdown.Item onSelect={() => newChat(null)}>
                            <Globe size={16} />
                            全部有权知识库
                          </Dropdown.Item>
                          {overview.libraries.map((l) => (
                            <Dropdown.Item
                              key={l.id}
                              onSelect={() => newChat(l.id)}
                            >
                              <Folder size={16} />
                              {l.name}
                            </Dropdown.Item>
                          ))}
                        </Dropdown.Content>
                      </Dropdown.Portal>
                    </Dropdown.Root>
                    <span className="push composer-mode">
                      <ModelPicker
                        key={spaceId + ":" + boot.user.id}
                        spaceId={spaceId}
                        defaultLabel={
                          overview.model?.configured
                            ? overview.model.label
                            : "配置模型"
                        }
                        value={questionModel}
                        onChange={setQuestionModel}
                        onSettings={() => {
                          setView("settings");
                          setSettingTab("models");
                        }}
                      />
                    </span>
                    <Dropdown.Root>
                      <Dropdown.Trigger
                        className={
                          "icon-button web-search-toggle " +
                          (webSearch ? "enabled" : "")
                        }
                        aria-label="联网搜索"
                        title={webSearch ? "联网搜索已开启" : "联网搜索已关闭"}
                      >
                        <Globe size={17} />
                        {webSearch && <i />}
                      </Dropdown.Trigger>
                      <Dropdown.Portal>
                        <Dropdown.Content
                          className="menu web-search-menu"
                          side="top"
                          align="end"
                          sideOffset={10}
                        >
                          <Dropdown.Label>联网补充</Dropdown.Label>
                          <p className="picker-status">
                            仅把本次问题发给搜索服务，不发送知识库正文。网页来源会单独标注。
                          </p>
                          <Dropdown.CheckboxItem
                            checked={webSearch}
                            disabled={
                              !searchStatus?.enabled || !searchStatus.allowed
                            }
                            onCheckedChange={setWebSearch}
                          >
                            启用联网搜索
                            {webSearch && <Check size={14} className="push" />}
                          </Dropdown.CheckboxItem>
                          {(!searchStatus?.enabled ||
                            !searchStatus.allowed) && (
                            <p className="picker-status">
                              {searchStatus?.can_manage
                                ? "请先配置并启用搜索服务"
                                : "请联系管理员配置或授权"}
                            </p>
                          )}
                          <Dropdown.Separator />
                          <Dropdown.Item
                            onSelect={() => {
                              setView("settings");
                              setSettingTab("web-search");
                            }}
                          >
                            <Settings size={15} />
                            搜索服务设置
                          </Dropdown.Item>
                        </Dropdown.Content>
                      </Dropdown.Portal>
                    </Dropdown.Root>
                    <button
                      className="send"
                      aria-label="发送问题"
                      disabled={asking || !question.trim()}
                      type="submit"
                    >
                      {asking ? (
                        <LoaderCircle size={18} className="spin" />
                      ) : (
                        <ArrowUp size={19} />
                      )}
                    </button>
                  </div>
                </form>
                <div className="composer-footnote">
                  {currentLibrary
                    ? "仅在「" + currentLibrary.name + "」中查找"
                    : "仅使用当前空间内你有权访问的资料"}
                </div>
              </section>
              <aside className="context-panel">
                <section className="source-card">
                  <div className="card-label">
                    资料来源
                    <span>
                      {
                        overview.documents.filter(
                          (d) =>
                            d.status === "ready" &&
                            (!libraryId || d.library_id === libraryId),
                        ).length
                      }{" "}
                      份
                    </span>
                  </div>
                  <Upload size={29} strokeWidth={1.4} />
                  <p>文件 · 文字 · 网页</p>
                  <button className="primary" onClick={openUpload}>
                    上传资料
                  </button>
                </section>
                <section className="mini-graph-card">
                  <button
                    className="card-heading"
                    onClick={() => setView("graph")}
                  >
                    知识图谱
                    <ChevronRight size={18} />
                  </button>
                  <KnowledgeGraph
                    mini
                    space={spaceId}
                    library={libraryId}
                    refresh={graphVersion}
                    context={{
                      question:
                        [...(thread?.messages || [])]
                          .reverse()
                          .find((m) => m.role === "user")?.content || "",
                      documentIds:
                        [...(thread?.messages || [])]
                          .reverse()
                          .find((m) => m.role === "assistant")
                          ?.citations.map((c) => c.id) || [],
                    }}
                    onFact={setFact}
                  />
                  <button
                    className="graph-caption"
                    onClick={() => setView("graph")}
                  >
                    探索资料之间的关系
                    <ArrowUpRight size={12} />
                  </button>
                </section>
              </aside>
            </>
          ) : (
            <div className="page-content">
              {view === "libraries" && (
                <>
                  <PageHeader
                    eyebrow="你的知识空间"
                    title="知识库"
                    description="让零散的资料，成为有脉络的知识。"
                    action={
                      isAdmin ? (
                        <button
                          className="primary"
                          onClick={() => setNewLibrary(true)}
                        >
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
                        onClick={() => {
                          setLibraryId(l.id);
                          setThread(null);
                          setView("chat");
                        }}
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
              )}
              {view === "files" && (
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
                      onChange={(e) =>
                        setLibraryId(Number(e.target.value) || null)
                      }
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
              )}
              {view === "graph" && (
                <>
                  <PageHeader
                    eyebrow="连接 · 发现"
                    title="知识图谱"
                    description="沿着关系探索知识，找到每个连接背后的依据。"
                    action={
                      <select
                        aria-label="图谱知识库"
                        value={libraryId || ""}
                        onChange={(e) =>
                          setLibraryId(Number(e.target.value) || null)
                        }
                      >
                        <option value="">全部有权知识库</option>
                        {overview.libraries.map((l) => (
                          <option key={l.id} value={l.id}>
                            {l.name}
                          </option>
                        ))}
                      </select>
                    }
                  />
                  <div className="full-graph">
                    <KnowledgeGraph
                      space={spaceId}
                      library={libraryId}
                      refresh={graphVersion}
                      onFact={setFact}
                    />
                  </div>
                  <div className="info-line">
                    <Network size={15} />
                    Neo4j 实时关系 · 每条关系均可追溯至已审核资料
                  </div>
                </>
              )}
              {view === "review" && (
                <>
                  <PageHeader
                    eyebrow={isAdmin ? "企业协作" : "我的资料"}
                    title={isAdmin ? "审核与申请" : "提交记录"}
                    description={
                      isAdmin
                        ? "确认知识的质量，也照顾每一份使用需要。"
                        : "管理员审核通过后，资料会进入企业知识库。"
                    }
                  />
                  <div className="tabs">
                    <button
                      className={reviewTab === "documents" ? "selected" : ""}
                      onClick={() => setReviewTab("documents")}
                    >
                      资料审核<span>{overview.pending}</span>
                    </button>
                    <button
                      className={reviewTab === "requests" ? "selected" : ""}
                      onClick={() => setReviewTab("requests")}
                    >
                      使用申请
                    </button>
                  </div>
                  {reviewTab === "documents" ? (
                    <div className="review-list">
                      {overview.documents
                        .filter(
                          (d) =>
                            d.status === "pending" || d.status === "rejected",
                        )
                        .map((d) => (
                          <div className="review-card" key={d.id}>
                            <div className="file-symbol">
                              <FileText size={22} />
                            </div>
                            <div className="review-info">
                              <h3>{d.title}</h3>
                              <p>
                                {d.uploader} · {d.characters} 字 ·{" "}
                                {statusName[d.status]}
                              </p>
                            </div>
                            <button
                              className="secondary"
                              onClick={() => showDoc(d.id)}
                            >
                              查看内容
                            </button>
                            {isAdmin && d.status === "pending" && (
                              <>
                                <button
                                  className="text-button"
                                  onClick={() => decision(d.id, false)}
                                >
                                  拒绝
                                </button>
                                <button
                                  className="primary"
                                  onClick={() => decision(d.id, true)}
                                >
                                  通过
                                </button>
                              </>
                            )}
                          </div>
                        ))}
                      {!overview.documents.some(
                        (d) =>
                          d.status === "pending" || d.status === "rejected",
                      ) && (
                        <Empty
                          icon={<CheckCircle2 size={32} />}
                          title="全部处理妥当"
                          text="有新的资料提交时，会出现在这里。"
                        />
                      )}
                    </div>
                  ) : (
                    <div className="review-list">
                      {requests.map((r) => (
                        <div key={r.id} className="review-card">
                          <div className="review-info">
                            <h3>{r.title}</h3>
                            <p>
                              {r.user} · {r.reason}
                            </p>
                            <span className="badge">
                              {statusName[r.status]}
                            </span>
                          </div>
                          {isAdmin && r.status === "pending" && (
                            <>
                              <button
                                className="secondary"
                                onClick={() =>
                                  decision(r.id, false, "requests")
                                }
                              >
                                拒绝
                              </button>
                              <button
                                className="primary"
                                onClick={() => decision(r.id, true, "requests")}
                              >
                                批准使用
                              </button>
                            </>
                          )}
                        </div>
                      ))}
                      {!requests.length && (
                        <Empty
                          icon={<ClipboardCheck size={32} />}
                          title="暂无使用申请"
                          text="查阅员的下载、复制和导出申请会显示在这里。"
                        />
                      )}
                    </div>
                  )}
                </>
              )}
              {view === "members" && (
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
                              {m.role === "admin"
                                ? "管理员 · 全部知识库"
                                : "查阅员 · 按知识库授权"}
                            </p>
                          </div>
                        </div>
                        {m.role !== "admin" &&
                          overview.libraries.map((l) => {
                            const a = m.access.find(
                              (a) => a.library_id === l.id,
                            );
                            return (
                              <div className="permission-row" key={l.id}>
                                <span>
                                  <Folder size={16} />
                                  {l.name}
                                </span>
                                <select
                                  aria-label={m.name + "的" + l.name + "权限"}
                                  value={
                                    !a
                                      ? "none"
                                      : a.download
                                        ? "download"
                                        : "read"
                                  }
                                  onChange={async (e) => {
                                    try {
                                      await api(
                                        `/libraries/${l.id}/members/${m.id}`,
                                        {
                                          read: e.target.value !== "none",
                                          download:
                                            e.target.value === "download",
                                        },
                                        "PATCH",
                                      );
                                      setMembers(
                                        await api(`/spaces/${spaceId}/members`),
                                      );
                                      notify("权限已更新");
                                    } catch (e) {
                                      fail(e);
                                    }
                                  }}
                                >
                                  <option value="none">无权访问</option>
                                  <option value="read">
                                    查阅与提问 · 使用需申请
                                  </option>
                                  <option value="download">
                                    查阅、下载、复制与导出
                                  </option>
                                </select>
                              </div>
                            );
                          })}
                      </div>
                    ))}
                  </div>
                </>
              )}
              {view === "settings" && (
                <div className="settings-content">
                  <PageHeader
                    title={
                      settingsItems.find((x) => x.id === settingTab)?.label ||
                      "设置"
                    }
                    description={
                      settingTab === "general"
                        ? "按照你的习惯，让工作更顺手。"
                        : undefined
                    }
                  />
                  {settingTab === "web-search" && (
                    <SearchSettings
                      key={spaceId}
                      spaceId={spaceId}
                      onChange={() => setSearchConfigVersion((v) => v + 1)}
                    />
                  )}
                  {settingTab === "models" && (
                    <ModelSettings
                      key={spaceId}
                      spaceId={spaceId}
                      spaceName={space?.name || "当前空间"}
                      onChange={() => refresh()}
                    />
                  )}
                  {settingTab === "general" && (
                    <>
                      <h3 className="settings-section-title">会话偏好</h3>
                      <div className="settings-card">
                        <div className="settings-row">
                          <div>
                            <strong>发送快捷键</strong>
                            <p>选择发送问题的按键方式</p>
                          </div>
                          <select
                            aria-label="发送快捷键"
                            value={sendShortcut}
                            onChange={(e) => setSendShortcut(e.target.value)}
                          >
                            <option value="enter">
                              Enter 发送，Shift + Enter 换行
                            </option>
                            <option value="mod_enter">
                              ⌘ / Ctrl + Enter 发送，Enter 换行
                            </option>
                          </select>
                        </div>
                        <div className="settings-row">
                          <div>
                            <strong>默认新会话范围</strong>
                            <p>知识库旁的“＋”仍会在该知识库内创建会话</p>
                          </div>
                          <select
                            aria-label="默认新会话范围"
                            value={defaultScope}
                            onChange={(e) => setDefaultScope(e.target.value)}
                          >
                            <option value="current">当前知识库</option>
                            <option value="global">全部有权知识库</option>
                          </select>
                        </div>
                        <div className="settings-row">
                          <div>
                            <strong>启动时恢复最近会话</strong>
                            <p>关闭后，启动时显示新会话首页</p>
                          </div>
                          <button
                            role="switch"
                            aria-checked={restoreSession}
                            aria-label="启动时恢复最近会话"
                            className={"switch " + (restoreSession ? "on" : "")}
                            onClick={() => setRestoreSession(!restoreSession)}
                          >
                            <i />
                          </button>
                        </div>
                      </div>
                      <button
                        className="primary save-settings"
                        onClick={saveSettings}
                      >
                        保存设置
                      </button>
                    </>
                  )}
                  {settingTab === "profile" && (
                    <>
                      <h3 className="settings-section-title">账户资料</h3>
                      <div className="settings-card">
                        <div className="settings-row">
                          <div className="profile-inline">
                            <Avatar size={48} />
                            <div>
                              <strong>{boot.user.name}</strong>
                              <p>{boot.user.plan} 会员 · 本地演示账户</p>
                            </div>
                          </div>
                        </div>
                        <div className="settings-row">
                          <label htmlFor="display-name">显示名称</label>
                          <input
                            id="display-name"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                          />
                        </div>
                      </div>
                      <button
                        className="primary save-settings"
                        onClick={saveSettings}
                      >
                        保存设置
                      </button>
                    </>
                  )}
                  {settingTab === "archives" && (
                    <>
                      <p className="subtle">
                        归档聊天会保留内容，恢复后会回到原来的知识库或全局会话中。
                      </p>
                      <div className="settings-card archived-chat-list">
                        {archiveLoading ? (
                          <p className="archive-status">
                            <LoaderCircle className="spin" size={17} />
                            正在加载归档聊天
                          </p>
                        ) : archiveError ? (
                          <p className="archive-status" role="alert">
                            {archiveError}
                            <button
                              className="secondary"
                              onClick={() => setArchivesVersion((v) => v + 1)}
                            >
                              重试
                            </button>
                          </p>
                        ) : archivedChats.length ? (
                          archivedChats.map((c) => (
                            <div className="settings-row" key={c.id}>
                              <div className="archived-chat-info">
                                <strong>{c.title}</strong>
                                <p>
                                  {overview.libraries.find(
                                    (l) => l.id === c.library_id,
                                  )?.name || "全局会话"}
                                </p>
                              </div>
                              <button
                                className="secondary"
                                disabled={chatBusy.has(c.id)}
                                onClick={() =>
                                  changeChat(c, { archived: false })
                                }
                              >
                                <ArchiveRestore size={16} />
                                恢复
                              </button>
                              <button
                                className="icon-button"
                                aria-label={"永久删除：" + c.title}
                                disabled={chatBusy.has(c.id)}
                                onClick={() => setDeleteChat(c)}
                              >
                                <Trash2 size={16} />
                              </button>
                            </div>
                          ))
                        ) : (
                          <Empty
                            icon={<Archive size={28} />}
                            title="还没有归档聊天"
                            text="归档后的聊天会显示在这里，随时可以恢复。"
                          />
                        )}
                      </div>
                    </>
                  )}
                  {settingTab === "appearance" && (
                    <>
                      <div className="theme-choices">
                        {[
                          { id: "dark", label: "深色", icon: Moon },
                          { id: "light", label: "浅色", icon: Sun },
                          { id: "system", label: "跟随系统", icon: Monitor },
                        ].map((t) => (
                          <button
                            key={t.id}
                            className={
                              "theme-option " + (theme === t.id ? "chosen" : "")
                            }
                            onClick={() => setTheme(t.id)}
                          >
                            <div className={"theme-preview " + t.id}>
                              <span />
                              <div>
                                <i />
                                <i />
                                <i />
                              </div>
                            </div>
                            <span>
                              <t.icon size={16} />
                              {t.label}
                              {theme === t.id && <Check size={16} />}
                            </span>
                          </button>
                        ))}
                      </div>
                      <button
                        className="primary save-settings"
                        onClick={saveSettings}
                      >
                        保存设置
                      </button>
                    </>
                  )}
                  {settingTab === "notifications" && (
                    <>
                      <div className="settings-card">
                        <div className="settings-row">
                          <div>
                            <strong>处理与审核提醒</strong>
                            <p>在应用内保留结果记录</p>
                          </div>
                          <button
                            role="switch"
                            aria-checked={notifications}
                            aria-label="通知开关"
                            className={"switch " + (notifications ? "on" : "")}
                            onClick={() => setNotifications(!notifications)}
                          >
                            <i />
                          </button>
                        </div>
                      </div>
                      <p className="subtle">
                        首版提供应用内处理状态，系统推送尚未接入。
                      </p>
                      <button
                        className="primary save-settings"
                        onClick={saveSettings}
                      >
                        保存设置
                      </button>
                    </>
                  )}
                  {settingTab === "plan" && (
                    <>
                      <div className="plan-card">
                        <span className="eyebrow">你的会员</span>
                        <h2>DataZone {boot.user.plan}</h2>
                        <p>本地演示方案 · 尚未启用计费</p>
                        <div className="usage-number">
                          {overview.documents.length}
                          <span>份已保存资料</span>
                        </div>
                        <div className="usage-bar">
                          <i />
                        </div>
                        <p>MySQL 持久保存 · Neo4j 关系图谱</p>
                      </div>
                      <div className="info-line">
                        <Shield size={16} />
                        本地数据由你掌握。示例账号等级不代表真实付费订阅。
                      </div>
                    </>
                  )}
                  {settingTab === "help" && (
                    <>
                      <div className="settings-card">
                        <div className="help-item">
                          <Upload size={21} />
                          <div>
                            <h3>从资料开始</h3>
                            <p>
                              支持文字、公开网页、TXT、Markdown、CSV、JSON
                              和文字型 PDF。首版单个文件不超过 10 MB。
                            </p>
                          </div>
                        </div>
                        <div className="help-item">
                          <Network size={21} />
                          <div>
                            <h3>让关系浮现</h3>
                            <p>
                              资料中使用“地球｜围绕｜太阳”这样的关系行，可自动生成带证据的图谱。普通关系句式也会尝试识别。没有证据时不会编造连线。
                            </p>
                          </div>
                        </div>
                        <div className="help-item">
                          <MessageSquare size={21} />
                          <div>
                            <h3>知道答案从哪里来</h3>
                            <p>
                              在“模型与 API”连接并启用模型后，AI
                              会根据有权访问的知识库回答。未配置或调用失败时会提示处理，不会用资料摘录代替回答。
                            </p>
                          </div>
                        </div>
                        <div className="help-item">
                          <Shield size={21} />
                          <div>
                            <h3>企业资料先审核</h3>
                            <p>
                              查阅员提交资料后，需要管理员批准。头像菜单可切换演示身份，体验审核和权限申请。
                            </p>
                          </div>
                        </div>
                      </div>
                      <p className="subtle">
                        DataZone 0.1.0 · Mac 开发预览版 ·
                        本地演示身份不可直接用于公网部署
                      </p>
                    </>
                  )}
                  {settingTab === "audit" && (
                    <div className="settings-card">
                      {audit.map((a) => (
                        <div className="settings-row" key={a.id}>
                          <div>
                            <strong>{a.action}</strong>
                            <p>{a.name}</p>
                          </div>
                          <span className="subtle">
                            {new Date(a.created + "Z").toLocaleString("zh-CN")}
                          </span>
                        </div>
                      ))}
                      {!audit.length && (
                        <Empty
                          icon={<History size={28} />}
                          title="还没有操作记录"
                          text="资料导入、审核和权限修改将留在这里。"
                        />
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </main>
      </div>
      <Modal
        open={!!renameChat}
        onOpenChange={(o) =>
          !o && !chatBusy.has(renameChat?.id || "") && setRenameChat(null)
        }
        title="重命名会话"
        description="给这次讨论起一个清楚的名字。"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (renameChat && renameTitle.trim())
              changeChat(renameChat, { title: renameTitle.trim() });
          }}
        >
          <label className="field-label" htmlFor="chat-title">
            会话名称
          </label>
          <input
            id="chat-title"
            className="full-width"
            autoFocus
            value={renameTitle}
            maxLength={100}
            onChange={(e) => setRenameTitle(e.target.value)}
          />
          <div className="chat-dialog-actions">
            <button
              type="button"
              className="secondary"
              disabled={chatBusy.has(renameChat?.id || "")}
              onClick={() => setRenameChat(null)}
            >
              取消
            </button>
            <button
              className="primary"
              disabled={
                chatBusy.has(renameChat?.id || "") || !renameTitle.trim()
              }
            >
              保存名称
            </button>
          </div>
        </form>
      </Modal>
      <Modal
        open={!!deleteChat}
        onOpenChange={(o) =>
          !o && !chatBusy.has(deleteChat?.id || "") && setDeleteChat(null)
        }
        title="永久删除聊天？"
        description="此操作无法撤销，聊天及其中的全部消息会被删除。知识库资料不会删除。"
      >
        <p className="delete-chat-name">{deleteChat?.title}</p>
        <div className="chat-dialog-actions">
          <button
            className="secondary"
            disabled={chatBusy.has(deleteChat?.id || "")}
            onClick={() => setDeleteChat(null)}
          >
            取消
          </button>
          <button
            className="primary destructive-button"
            disabled={chatBusy.has(deleteChat?.id || "")}
            onClick={() =>
              deleteChat && changeChat(deleteChat, undefined, true)
            }
          >
            永久删除
          </button>
        </div>
      </Modal>
      <Modal
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        title="添加资料"
        description={
          isAdmin
            ? "整理之后，即可在知识库中提问和探索。"
            : "提交后由管理员审核，通过后加入企业知识库。"
        }
      >
        <label className="field-label" htmlFor="upload-library">
          保存到
        </label>
        <select
          id="upload-library"
          className="full-width"
          value={uploadLib}
          onChange={(e) => {
            if (e.target.value === "new") {
              setInlineLibrary(true);
              return;
            }
            setUploadLib(Number(e.target.value));
          }}
        >
          {overview.libraries.map((l) => (
            <option key={l.id} value={l.id}>
              {l.name}
            </option>
          ))}
          {!overview.libraries.length && <option value="">请选择知识库</option>}
          {isAdmin && <option value="new">＋ 新增知识库…</option>}
        </select>
        {isAdmin && !inlineLibrary && (
          <button
            className="inline-library-entry"
            onClick={() => setInlineLibrary(true)}
          >
            <Plus size={14} />
            新增知识库
          </button>
        )}
        {inlineLibrary && isAdmin && (
          <div className="inline-library-create">
            <input
              aria-label="新增知识库名称"
              autoFocus
              placeholder="输入新知识库名称"
              maxLength={80}
              value={inlineLibraryName}
              onChange={(e) => setInlineLibraryName(e.target.value)}
            />
            <button
              className="secondary"
              disabled={creatingLibrary || !inlineLibraryName.trim()}
              onClick={async () => {
                setCreatingLibrary(true);
                try {
                  const r = await api<{ id: number }>(
                    `/spaces/${spaceId}/libraries`,
                    { name: inlineLibraryName.trim() },
                    "POST",
                  );
                  await refresh();
                  setUploadLib(r.id);
                  setInlineLibrary(false);
                  setInlineLibraryName("");
                  notify("知识库已创建，当前资料将保存到这里");
                } catch (e) {
                  fail(e);
                } finally {
                  setCreatingLibrary(false);
                }
              }}
            >
              {creatingLibrary ? "创建中…" : "创建并选中"}
            </button>
            <button
              className="icon-button"
              aria-label="取消新增知识库"
              onClick={() => setInlineLibrary(false)}
            >
              <X size={16} />
            </button>
          </div>
        )}
        <div className="tabs upload-tabs">
          {[
            { id: "file", label: "文件", icon: Paperclip },
            { id: "text", label: "文字", icon: AlignLeft },
            { id: "web", label: "网页", icon: Link },
          ].map((t) => (
            <button
              key={t.id}
              className={uploadTab === t.id ? "selected" : ""}
              onClick={() => setUploadTab(t.id)}
            >
              <t.icon size={16} />
              {t.label}
            </button>
          ))}
        </div>
        {uploadTab === "file" ? (
          <>
            <input
              ref={fileInput}
              type="file"
              hidden
              accept=".txt,.md,.pdf,.csv,.json"
              onChange={(e) =>
                e.target.files?.[0] && importContent(e.target.files[0])
              }
            />
            <button
              className="dropzone"
              disabled={uploading}
              onClick={() => fileInput.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                if (e.dataTransfer.files[0])
                  importContent(e.dataTransfer.files[0]);
              }}
            >
              {uploading ? (
                <LoaderCircle size={32} className="spin" />
              ) : (
                <Upload size={32} strokeWidth={1.4} />
              )}
              <strong>
                {uploading ? "正在导入…" : "拖入资料，或点击选择"}
              </strong>
              <span>TXT、Markdown、CSV、JSON、PDF · 最高 10 MB</span>
            </button>
            <p className="subtle">
              PDF 需要包含可选择的文字；扫描件、音视频和 Office
              文档解析尚未启用。
            </p>
          </>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              importContent();
            }}
          >
            {uploadTab === "text" ? (
              <>
                <label className="field-label" htmlFor="source-title">
                  资料名称
                </label>
                <input
                  id="source-title"
                  required
                  value={uploadTitle}
                  onChange={(e) => setUploadTitle(e.target.value)}
                  placeholder="为这份知识起一个名字"
                  maxLength={240}
                />
                <label className="field-label" htmlFor="source-content">
                  内容
                </label>
                <textarea
                  id="source-content"
                  required
                  rows={7}
                  value={uploadContent}
                  onChange={(e) => setUploadContent(e.target.value)}
                  placeholder={"粘贴正文…\n关系示例：地球｜围绕｜太阳"}
                />
              </>
            ) : (
              <>
                <label className="field-label" htmlFor="web-url">
                  公开网页链接
                </label>
                <input
                  id="web-url"
                  type="url"
                  required
                  value={webUrl}
                  onChange={(e) => setWebUrl(e.target.value)}
                  placeholder="https://example.com/article"
                />
                <p className="subtle">
                  仅读取公开 HTTPS 网页，不支持需要登录的页面。
                </p>
              </>
            )}
            <button
              className="primary full-width"
              disabled={uploading}
              type="submit"
            >
              {uploading ? (
                <LoaderCircle size={16} className="spin" />
              ) : (
                <Plus size={16} />
              )}
              添加到知识库
            </button>
          </form>
        )}
      </Modal>
      <Modal
        open={!!document}
        onOpenChange={(o) => !o && setDocument(null)}
        title={document?.title || "资料"}
        description={
          document
            ? `${document.uploader} · ${document.kind} · ${statusName[document.status]}`
            : undefined
        }
      >
        {document && (
          <>
            <div className="document-toolbar">
              <span className={"badge " + document.status}>
                {statusName[document.status]}
              </span>
              {document.source_url && (
                <a href={document.source_url} target="_blank" rel="noreferrer">
                  原始网页
                  <ExternalLink size={13} />
                </a>
              )}
              <button
                className="secondary push"
                onClick={() => downloadDoc(document)}
              >
                <Download size={15} />
                {document.can_download
                  ? document.has_original
                    ? "下载原文件"
                    : "导出文本"
                  : "申请使用"}
              </button>
            </div>
            <div className="document-body">{document.content}</div>
            {document.status === "failed" && (
              <button
                className="secondary"
                onClick={async () => {
                  try {
                    await api(
                      "/documents/" + document.id + "/retry",
                      {},
                      "POST",
                    );
                    setDocument(null);
                    await refresh();
                    notify("已重新排队");
                  } catch (e) {
                    fail(e);
                  }
                }}
              >
                <RefreshCw size={16} />
                重新整理
              </button>
            )}
          </>
        )}
      </Modal>
      <Modal
        open={!!fact}
        onOpenChange={(o) => !o && setFact(null)}
        title="关系的依据"
        description="每一条连接，都应该有出处。"
      >
        {fact && (
          <>
            <div className="fact-label">
              <Network size={22} />
              {fact.label}
            </div>
            <blockquote>{fact.evidence}</blockquote>
            <button
              className="source-link"
              onClick={() => {
                showDoc(fact.document_id);
                setFact(null);
              }}
            >
              <FileText size={17} />
              {fact.title}
              <ChevronRight size={17} />
            </button>
          </>
        )}
      </Modal>
      <Modal
        open={newLibrary}
        onOpenChange={setNewLibrary}
        title="新建知识库"
        description="为一个主题，留一处专属的知识空间。"
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await api(
                `/spaces/${spaceId}/libraries`,
                { name: libraryName },
                "POST",
              );
              setNewLibrary(false);
              setLibraryName("");
              await refresh();
              notify("知识库已创建");
            } catch (e) {
              fail(e);
            }
          }}
        >
          <label className="field-label" htmlFor="library-name">
            名称
          </label>
          <input
            id="library-name"
            autoFocus
            value={libraryName}
            onChange={(e) => setLibraryName(e.target.value)}
            required
            maxLength={80}
            placeholder="例如：项目资料库"
          />
          <button className="primary full-width" type="submit">
            创建知识库
          </button>
        </form>
      </Modal>
      <Modal
        open={searchOpen}
        onOpenChange={setSearchOpen}
        title="搜索知识与会话"
        description="在当前空间中快速找到需要的内容。"
      >
        <div className="search-input modal-search">
          <Search size={18} />
          <input
            autoFocus
            aria-label="全局搜索"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="搜索资料、会话…"
          />
          <Command size={14} />
          <span>K</span>
        </div>
        <div className="search-results">
          {overview.chats
            .filter((c) => c.title.includes(search))
            .map((c) => (
              <button
                key={c.id}
                onClick={() => {
                  openChat(c.id);
                  setSearchOpen(false);
                  setSearch("");
                }}
              >
                <MessageSquare size={17} />
                <span>{c.title}</span>
                <ChevronRight size={15} />
              </button>
            ))}
          {overview.documents
            .filter((d) => d.title.includes(search))
            .map((d) => (
              <button
                key={d.id}
                onClick={() => {
                  showDoc(d.id);
                  setSearchOpen(false);
                  setSearch("");
                }}
              >
                <FileText size={17} />
                <span>{d.title}</span>
                <small>{statusName[d.status]}</small>
              </button>
            ))}
        </div>
      </Modal>
      {notice && (
        <div role="status" className="toast">
          <CheckCircle2 size={17} />
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="toast error">
          <AlertCircle size={18} />
          <span>{error}</span>
          <button
            className="icon-button"
            aria-label="关闭错误"
            onClick={() => setError("")}
          >
            <X size={16} />
          </button>
        </div>
      )}
    </>
  );
}
function PageHeader({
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
function Empty({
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
function DocumentTable({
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

createRoot(window.document.getElementById("root")!).render(<App />);
