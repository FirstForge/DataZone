import { useEffect, useState } from "react";
import { api } from "./api";
import { Globe, LoaderCircle } from "lucide-react";
export type SearchConfig = {
  provider: "tavily" | "brave" | "searxng";
  base_url: string;
  enabled: boolean;
  allow_readers: boolean;
  allow_private: boolean;
};
export type SearchStatus = {
  configured: boolean;
  enabled: boolean;
  allowed: boolean;
  can_manage: boolean;
  provider: string;
  has_key: boolean;
  config: SearchConfig | null;
};
const initial: SearchConfig = {
  provider: "tavily",
  base_url: "https://api.tavily.com",
  enabled: false,
  allow_readers: false,
  allow_private: false,
};
export default function SearchSettings({
  spaceId,
  onChange,
}: {
  spaceId: number;
  onChange: () => void;
}) {
  const [state, setState] = useState<SearchStatus | null>(null),
    [config, setConfig] = useState<SearchConfig>(initial),
    [key, setKey] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [success, setSuccess] = useState("");
  useEffect(() => {
    let alive = true;
    api<SearchStatus>(`/spaces/${spaceId}/search-settings`)
      .then((d) => {
        if (alive) {
          setState(d);
          if (d.config) setConfig(d.config);
        }
      })
      .catch((e) => {
        if (alive) setError(e.message);
      });
    return () => {
      alive = false;
    };
  }, [spaceId]);
  async function save() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const d = await api<SearchStatus>(
        `/spaces/${spaceId}/search-settings`,
        { config, api_key: key.trim() || null },
        "PUT",
      );
      setState(d);
      if (d.config) setConfig(d.config);
      setKey("");
      setSuccess("搜索设置已保存");
      onChange();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="search-settings">
      <div className="info-line">
        <Globe size={17} />
        联网补充与知识库回答分开标注来源。
      </div>
      <p className="subtle">
        开启后，仅本次输入的问题会发给搜索服务，不会发送知识库正文或聊天历史。搜索结果再交给所选模型回答。第三方服务可能产生费用。
      </p>
      {state?.can_manage ? (
        <>
          <div className="settings-card">
            <div className="settings-row">
              <strong>启用联网搜索</strong>
              <button
                className={"switch " + (config.enabled ? "on" : "")}
                role="switch"
                aria-label="启用联网搜索"
                aria-checked={config.enabled}
                onClick={() =>
                  setConfig({ ...config, enabled: !config.enabled })
                }
              >
                <i />
              </button>
            </div>
            <div className="settings-row">
              <strong>搜索服务</strong>
              <select
                aria-label="搜索服务"
                value={config.provider}
                onChange={(e) => {
                  const provider = e.target.value as SearchConfig["provider"];
                  setConfig({
                    ...config,
                    provider,
                    base_url:
                      provider === "brave"
                        ? "https://api.search.brave.com"
                        : provider === "tavily"
                          ? "https://api.tavily.com"
                          : "http://localhost:8080",
                    allow_private: provider === "searxng",
                  });
                  setKey("");
                }}
              >
                <option value="tavily">Tavily</option>
                <option value="brave">Brave Search</option>
                <option value="searxng">自建 SearXNG</option>
              </select>
            </div>
            {config.provider === "searxng" ? (
              <>
                <div className="settings-row">
                  <label htmlFor="search-url">服务地址</label>
                  <input
                    id="search-url"
                    value={config.base_url}
                    onChange={(e) =>
                      setConfig({ ...config, base_url: e.target.value })
                    }
                  />
                </div>
                <div className="settings-row">
                  <strong>允许本地 / 内网服务</strong>
                  <input
                    type="checkbox"
                    aria-label="允许搜索连接本地或内网"
                    checked={config.allow_private}
                    onChange={(e) =>
                      setConfig({ ...config, allow_private: e.target.checked })
                    }
                  />
                </div>
                <p className="subtle search-setting-note">
                  SearXNG 实例需启用 JSON 搜索格式；不会自动安装或连接公共实例。
                </p>
              </>
            ) : (
              <div className="settings-row">
                <label htmlFor="search-key">API 密钥</label>
                <input
                  id="search-key"
                  type="password"
                  autoComplete="off"
                  value={key}
                  placeholder={
                    state.has_key
                      ? "已保存，留空保持不变"
                      : "填写所选搜索服务的密钥"
                  }
                  onChange={(e) => setKey(e.target.value)}
                />
              </div>
            )}
            <div className="settings-row">
              <div>
                <strong>允许企业查阅员使用</strong>
                <p>默认关闭，由管理员统一授权</p>
              </div>
              <button
                className={"switch " + (config.allow_readers ? "on" : "")}
                role="switch"
                aria-label="允许查阅员联网搜索"
                aria-checked={config.allow_readers}
                onClick={() =>
                  setConfig({ ...config, allow_readers: !config.allow_readers })
                }
              >
                <i />
              </button>
            </div>
          </div>
          <button
            className="primary save-settings"
            disabled={busy}
            onClick={save}
          >
            {busy && <LoaderCircle size={15} className="spin" />}保存搜索设置
          </button>
        </>
      ) : (
        state && (
          <div className="settings-card">
            <div className="settings-row">
              {state.enabled && state.allowed
                ? "管理员已允许你使用联网搜索"
                : "搜索服务由空间管理员配置，请联系管理员开通。"}
            </div>
          </div>
        )
      )}
      {error && (
        <p role="alert" className="model-feedback error">
          {error}
        </p>
      )}
      {success && (
        <p role="status" className="model-feedback">
          {success}
        </p>
      )}
      {!state && !error && <p className="subtle">正在读取搜索设置…</p>}
    </div>
  );
}
