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
import AccountSettings from "../AccountSettings";
import TeamManagement from "../TeamManagement";
import SearchSettings from "../SearchSettings";
import ModelSettings from "../ModelSettings";
type Props = {
  boot: Bootstrap;
  space?: Space;
  spaceId: number;
  settingsItems: { id: string; label: string }[];
  settingTab: string;
  name: string;
  setName: (v: string) => void;
  sendShortcut: string;
  setSendShortcut: (v: string) => void;
  defaultScope: string;
  setDefaultScope: (v: string) => void;
  restoreSession: boolean;
  setRestoreSession: (v: boolean) => void;
  saveSettings: () => void;
  archiveLoading: boolean;
  archiveError: string;
  archivedChats: Chat[];
  overview: Overview;
  chatBusy: Set<string>;
  changeChat: (
    c: Chat,
    p: { archived?: boolean; pinned?: boolean; title?: string },
  ) => void;
  setDeleteChat: (c: Chat) => void;
  theme: string;
  setTheme: (v: string) => void;
  notifications: boolean;
  setNotifications: (v: boolean) => void;
  audit: { id: string; action: string; name: string; created: string }[];
  onSignedOut: () => void;
  onTeamChanged: () => void;
  onSearchChanged: () => void;
  onModelChanged: () => Promise<unknown>;
  reloadArchives: () => void;
};

export default function SettingsPage({
  boot,
  space,
  spaceId,
  settingsItems,
  settingTab,
  name,
  setName,
  sendShortcut,
  setSendShortcut,
  defaultScope,
  setDefaultScope,
  restoreSession,
  setRestoreSession,
  saveSettings,
  archiveLoading,
  archiveError,
  archivedChats,
  overview,
  chatBusy,
  changeChat,
  setDeleteChat,
  theme,
  setTheme,
  notifications,
  setNotifications,
  audit,
  onSignedOut,
  onTeamChanged,
  onSearchChanged,
  onModelChanged,
  reloadArchives,
}: Props) {
  return (
    <div className="settings-content">
      <PageHeader
        title={settingsItems.find((x) => x.id === settingTab)?.label || "设置"}
        description={
          settingTab === "general" ? "按照你的习惯，让工作更顺手。" : undefined
        }
      />
      {settingTab === "account" && (
        <AccountSettings
          instanceAdmin={!!boot.user.instance_admin}
          onSignedOut={onSignedOut}
        />
      )}
      {settingTab === "teams" && (
        <TeamManagement
          spaceId={spaceId}
          role={space?.role || ""}
          kind={space?.kind || ""}
          onChanged={onTeamChanged}
        />
      )}
      {settingTab === "web-search" && (
        <SearchSettings
          key={spaceId}
          spaceId={spaceId}
          onChange={onSearchChanged}
        />
      )}
      {settingTab === "models" && (
        <ModelSettings
          key={spaceId}
          spaceId={spaceId}
          spaceName={space?.name || "当前空间"}
          onChange={onModelChanged}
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
                <option value="enter">Enter 发送，Shift + Enter 换行</option>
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
          <button className="primary save-settings" onClick={saveSettings}>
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
                  <p>{boot.demo ? "本地演示账户" : "自部署账号"}</p>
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
          <button className="primary save-settings" onClick={saveSettings}>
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
                <button className="secondary" onClick={reloadArchives}>
                  重试
                </button>
              </p>
            ) : archivedChats.length ? (
              archivedChats.map((c) => (
                <div className="settings-row" key={c.id}>
                  <div className="archived-chat-info">
                    <strong>{c.title}</strong>
                    <p>
                      {overview.libraries.find((l) => l.id === c.library_id)
                        ?.name || "全局会话"}
                    </p>
                  </div>
                  <button
                    className="secondary"
                    disabled={chatBusy.has(c.id)}
                    onClick={() => changeChat(c, { archived: false })}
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
                className={"theme-option " + (theme === t.id ? "chosen" : "")}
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
          <button className="primary save-settings" onClick={saveSettings}>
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
          <p className="subtle">首版提供应用内处理状态，系统推送尚未接入。</p>
          <button className="primary save-settings" onClick={saveSettings}>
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
                  支持文字、公开网页、TXT、Markdown、CSV、JSON 和文字型
                  PDF。首版单个文件不超过 10 MB。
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
                  查阅员提交资料后，需要管理员批准。团队所有者可在“团队管理”邀请成员。
                </p>
              </div>
            </div>
          </div>
          <p className="subtle">
            DataZone 0.1.0 · Mac 开发预览版 ·
            团队账号、资料和权限由当前服务器统一管理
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
  );
}
