import { useEffect, useRef, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Plus,
  X,
  Check,
  CheckCircle2,
  AlertCircle,
  LoaderCircle,
  PlugZap,
  ArrowUpRight,
  ShieldCheck,
  Pencil,
  Trash2,
  ChevronDown,
  KeyRound,
  Server,
  FlaskConical,
  RefreshCw,
  CheckCheck,
} from "lucide-react";
import { api } from "./api";
export type ModelStatus = {
  configured: boolean;
  id: string | null;
  name: string;
  model: string;
  label: string;
  protocol?: string;
};
type Config = {
  name: string;
  provider: string;
  protocol: string;
  base_url: string;
  model: string;
  auth: string;
  allow_private: boolean;
  timeout: number;
  max_output_tokens: number;
  token_parameter: string;
  api_version: string;
  parameters: Record<string, unknown>;
};
type Preset = Pick<
  Config,
  "provider" | "name" | "protocol" | "base_url" | "auth"
> & { id: string; hint: string; allow_private?: boolean };
type Profile = {
  id: string;
  config: Config;
  has_key: boolean;
  models?: string[];
};
type ModelState = {
  can_manage: boolean;
  active: ModelStatus;
  profiles: Profile[];
  legacy_available: boolean;
};
const blank: Config = {
  name: "",
  provider: "openai",
  protocol: "openai_responses",
  base_url: "https://api.openai.com/v1",
  model: "",
  auth: "bearer",
  allow_private: false,
  timeout: 120,
  max_output_tokens: 2048,
  token_parameter: "auto",
  api_version: "",
  parameters: {},
};
export default function ModelSettings({
  spaceId,
  spaceName,
  onChange,
}: {
  spaceId: number;
  spaceName: string;
  onChange: () => Promise<unknown>;
}) {
  const [state, setState] = useState<ModelState | null>(null),
    [presets, setPresets] = useState<Preset[]>([]),
    [protocols, setProtocols] = useState<Record<string, string>>({}),
    [open, setOpen] = useState(false),
    [config, setConfig] = useState<Config>(blank),
    [editing, setEditing] = useState<Profile | null>(null),
    [key, setKey] = useState(""),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [success, setSuccess] = useState(""),
    [testResult, setTestResult] = useState(""),
    [models, setModels] = useState<string[]>([]),
    [parameters, setParameters] = useState("{}"),
    [confirmDelete, setConfirmDelete] = useState<Profile | null>(null);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    load();
    api<{ providers: Preset[]; protocols: Record<string, string> }>(
      "/model-presets",
    )
      .then((x) => {
        setPresets(x.providers);
        setProtocols(x.protocols);
      })
      .catch((e) => setError(e.message));
    return () => {
      alive.current = false;
    };
  }, [spaceId]);
  async function load() {
    try {
      const data = await api<ModelState>(`/spaces/${spaceId}/model-settings`);
      if (alive.current) setState(data);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  function update<K extends keyof Config>(field: K, value: Config[K]) {
    setConfig((c) => ({ ...c, [field]: value }));
    if (["base_url", "protocol", "auth"].includes(field)) setModels([]);
    setTestResult("");
    setError("");
  }
  function applyPreset(id: string) {
    const p = presets.find((x) => x.id === id);
    if (!p) return;
    setConfig({
      ...blank,
      provider: p.id,
      name: p.name,
      protocol: p.protocol,
      base_url: p.base_url,
      auth: p.auth,
      allow_private: !!p.allow_private,
    });
    setKey("");
    setModels([]);
    setParameters("{}");
    setTestResult("");
    setError("");
  }
  function edit(profile?: Profile) {
    setEditing(profile || null);
    setConfig(profile ? { ...profile.config } : { ...blank, name: "OpenAI" });
    setKey("");
    setModels(profile?.models || []);
    setParameters(JSON.stringify(profile?.config.parameters || {}, null, 2));
    setError("");
    setSuccess("");
    setTestResult("");
    setOpen(true);
  }
  function draft() {
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(parameters);
      if (!parsed || Array.isArray(parsed) || typeof parsed !== "object")
        throw new Error();
    } catch {
      throw new Error("高级参数需要填写 JSON 对象，例如 {}");
    }
    return {
      id: editing?.id || null,
      config: { ...config, parameters: parsed },
      api_key: key.trim() || null,
      models,
    };
  }
  async function perform(action: "save" | "test" | "models") {
    setBusy(action);
    setError("");
    setSuccess("");
    setTestResult("");
    try {
      const payload = draft();
      if (action === "save") {
        await api<Profile>(
          `/spaces/${spaceId}/model-profiles`,
          payload,
          "POST",
        );
        setKey("");
        setOpen(false);
        await load();
        if (alive.current) {
          await onChange();
          setSuccess("连接已保存。选择“用于问答”后生效。");
        }
      } else if (action === "test") {
        const r = await api<{ ok: boolean; model: string; reply: string }>(
          `/spaces/${spaceId}/model-profiles/test`,
          payload,
          "POST",
        );
        setTestResult(`已收到 ${r.model} 的回复：${r.reply}`);
      } else {
        const r = await api<{ models: string[] }>(
          `/spaces/${spaceId}/model-profiles/models`,
          payload,
          "POST",
        );
        setModels(r.models);
        if (!r.models.length)
          setError("服务没有返回可用模型，你仍然可以手填模型 ID");
        else
          setSuccess(`已获取 ${r.models.length} 个模型，点击模型输入框选择。`);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  async function activate(id: string) {
    setBusy("selection");
    setError("");
    try {
      await api(
        `/spaces/${spaceId}/model-selection`,
        { profile_id: id },
        "POST",
      );
      await load();
      if (alive.current) {
        await onChange();
        setSuccess("模型已启用，下次问答将使用所选服务。");
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  async function remove() {
    if (!confirmDelete) return;
    setBusy("delete");
    try {
      const r = await api<{ warning: string }>(
        `/spaces/${spaceId}/model-profiles/${confirmDelete.id}`,
        undefined,
        "DELETE",
      );
      setConfirmDelete(null);
      await load();
      if (alive.current) {
        await onChange();
        setSuccess(r.warning || "连接已删除");
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  const preset = presets.find((x) => x.id === config.provider);
  return (
    <div className="model-settings">
      <div className="model-space-label">
        <Server size={15} />
        <span>{spaceName}</span>
        <span>· 模型配置仅在当前空间生效</span>
      </div>
      {state ? (
        <>
          <section className="model-current">
            <div className="model-current-symbol">
              <PlugZap size={23} />
            </div>
            <div>
              <span className="eyebrow">当前问答模型</span>
              <h3>
                {state.active.configured ? state.active.name : "未配置模型"}
              </h3>
              <p>
                {state.active.configured
                  ? state.active.model
                  : state.can_manage
                    ? "添加连接并选择“用于问答”后，即可开始提问。"
                    : "请联系空间管理员配置问答模型。"}
              </p>
            </div>
            <span className="badge model-active-badge">
              {state.active.configured && <Check size={12} />}
              {state.active.configured ? "使用中" : "待配置"}
            </span>
          </section>
          <div className="model-section-heading">
            <div>
              <h3>模型连接</h3>
              <p>
                {state.can_manage
                  ? "保存多个连接，按需要切换。"
                  : "由空间管理员统一配置与管理。"}
              </p>
            </div>
            {state.can_manage && (
              <button className="primary" onClick={() => edit()}>
                <Plus size={15} />
                添加连接
              </button>
            )}
          </div>
          {state.can_manage ? (
            <>
              {state.profiles.length ? (
                <div className="model-profile-list">
                  {state.profiles.map((p) => (
                    <div className="model-profile" key={p.id}>
                      <div className="model-provider-symbol">
                        {p.config.name.slice(0, 1).toUpperCase()}
                      </div>
                      <div className="model-profile-info">
                        <strong>{p.config.name}</strong>
                        <p>{p.config.model}</p>
                        <span>
                          {protocols[p.config.protocol] || p.config.protocol}
                          {p.has_key
                            ? " · 密钥已安全保存"
                            : p.config.auth === "none"
                              ? " · 无需密钥"
                              : ""}
                        </span>
                      </div>
                      <div className="model-profile-actions">
                        {state.active.id === p.id ? (
                          <span className="subtle">
                            <Check size={13} />
                            使用中
                          </span>
                        ) : (
                          <button
                            className="secondary"
                            disabled={!!busy}
                            onClick={() => activate(p.id)}
                          >
                            用于问答
                          </button>
                        )}
                        <button
                          className="icon-button"
                          title="编辑连接"
                          aria-label={"编辑" + p.config.name}
                          onClick={() => edit(p)}
                        >
                          <Pencil size={16} />
                        </button>
                        <button
                          className="icon-button"
                          title="删除连接"
                          aria-label={"删除" + p.config.name}
                          onClick={() => setConfirmDelete(p)}
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="model-empty">
                  <PlugZap size={30} strokeWidth={1.4} />
                  <h3>连接你习惯的模型</h3>
                  <p>OpenAI、DeepSeek、智谱、MiMo，或本地模型。</p>
                  <button className="secondary" onClick={() => edit()}>
                    添加第一个连接
                    <ArrowUpRight size={14} />
                  </button>
                </div>
              )}
              {state.legacy_available && (
                <button
                  className="secondary legacy-import"
                  disabled={!!busy}
                  onClick={async () => {
                    setBusy("import");
                    try {
                      await api(
                        `/spaces/${spaceId}/model-profiles/import-legacy`,
                        {},
                        "POST",
                      );
                      await load();
                      setSuccess("旧配置已导入。选择“用于问答”后生效。");
                    } catch (e) {
                      setError((e as Error).message);
                    } finally {
                      setBusy("");
                    }
                  }}
                >
                  <RefreshCw size={14} />
                  导入旧版环境配置
                </button>
              )}
            </>
          ) : (
            <div className="info-line">
              <ShieldCheck size={16} />
              如需更换模型或接口，请联系企业空间管理员。
            </div>
          )}
          <div className="model-security-note">
            <ShieldCheck size={18} />
            <p>
              密钥保存在服务端安全凭据存储中。启用云端模型后，提问和有权访问的相关资料会发送到你选择的服务。连接测试只发送固定短文本，不发送知识库资料。
            </p>
          </div>
          <details className="model-protocol-note">
            <summary>
              支持哪些服务和协议？
              <ChevronDown size={15} />
            </summary>
            <p>
              内置 {presets.length} 个服务预设，支持 OpenAI Chat
              Completions、Responses、Anthropic Messages、Gemini、Ollama 和
              Azure 部署接口。兼容服务可自定义地址、模型 ID
              与认证方式。不同地区、套餐的密钥和地址需配套使用。
            </p>
          </details>
        </>
      ) : (
        <div className="loading-line">
          <LoaderCircle size={17} className="spin" />
          正在读取连接配置…
        </div>
      )}
      {success && !open && (
        <div className="model-feedback success" role="status">
          <CheckCircle2 size={16} />
          {success}
        </div>
      )}
      {error && !open && (
        <div className="model-feedback error" role="alert">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <Dialog.Root
        open={open}
        onOpenChange={(o) => {
          setOpen(o);
          if (!o) {
            setKey("");
            setError("");
          }
        }}
      >
        <Dialog.Portal>
          <Dialog.Overlay className="overlay" />
          <Dialog.Content className="modal model-editor">
            <div className="modal-heading">
              <div>
                <Dialog.Title>
                  {editing ? "编辑模型连接" : "添加模型连接"}
                </Dialog.Title>
                <Dialog.Description>
                  {spaceName} · 保存连接后，可单独选择是否用于问答。
                </Dialog.Description>
              </div>
              <Dialog.Close className="icon-button" aria-label="关闭模型连接">
                <X size={20} />
              </Dialog.Close>
            </div>
            <fieldset disabled={!!busy}>
              <div className="model-form-grid">
                <label>
                  <span>服务商</span>
                  <select
                    aria-label="服务商"
                    value={config.provider}
                    onChange={(e) => applyPreset(e.target.value)}
                  >
                    {presets.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>连接名称</span>
                  <input
                    aria-label="连接名称"
                    maxLength={80}
                    value={config.name}
                    onChange={(e) => update("name", e.target.value)}
                  />
                </label>
              </div>
              {preset && <p className="model-preset-hint">{preset.hint}</p>}
              <div className="model-form-grid">
                <label>
                  <span>接口协议</span>
                  <select
                    aria-label="接口协议"
                    value={config.protocol}
                    onChange={(e) => {
                      const p = e.target.value;
                      setConfig((c) => ({
                        ...c,
                        protocol: p,
                        auth:
                          p === "gemini"
                            ? "x-goog-api-key"
                            : p === "anthropic"
                              ? "x-api-key"
                              : p === "ollama"
                                ? "none"
                                : c.auth,
                      }));
                      setTestResult("");
                    }}
                  >
                    {Object.entries(protocols).map(([id, name]) => (
                      <option key={id} value={id}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>认证方式</span>
                  <select
                    aria-label="认证方式"
                    value={config.auth}
                    onChange={(e) => update("auth", e.target.value)}
                  >
                    <option value="bearer">Bearer Token</option>
                    <option value="api-key">api-key</option>
                    <option value="x-api-key">x-api-key</option>
                    <option value="x-goog-api-key">x-goog-api-key</option>
                    <option value="none">无需认证（本地服务）</option>
                  </select>
                </label>
              </div>
              <label className="model-field">
                <span>基础地址</span>
                <input
                  aria-label="API 基础地址"
                  type="url"
                  value={config.base_url}
                  onChange={(e) => update("base_url", e.target.value)}
                  placeholder="https://api.example.com/v1"
                  spellCheck={false}
                />
              </label>
              {config.auth !== "none" && (
                <label className="model-field">
                  <span>
                    API 密钥
                    {editing?.has_key && <small>已保存 · 留空保留</small>}
                  </span>
                  <input
                    aria-label="API 密钥"
                    type="password"
                    autoComplete="new-password"
                    value={key}
                    onChange={(e) => {
                      setKey(e.target.value);
                      setTestResult("");
                    }}
                    placeholder={
                      editing?.has_key
                        ? "留空保留已有密钥；改地址后需重新输入"
                        : "输入该服务的 API Key"
                    }
                    spellCheck={false}
                  />
                </label>
              )}
              <label className="model-field">
                <span>
                  {config.protocol === "azure_chat" ? "部署名称" : "模型 ID"}
                  <small>按账户实际可用模型填写</small>
                </span>
                <div className="model-id-row">
                  <input
                    aria-label="模型 ID"
                    list="available-model-ids"
                    value={config.model}
                    onChange={(e) => update("model", e.target.value)}
                    placeholder={
                      config.protocol === "ollama"
                        ? "例如 qwen3:8b"
                        : "填写模型 ID 或从列表选择"
                    }
                    spellCheck={false}
                  />
                  <button
                    className="secondary"
                    type="button"
                    disabled={
                      !config.base_url || config.protocol === "azure_chat"
                    }
                    onClick={() => perform("models")}
                  >
                    {busy === "models" ? (
                      <LoaderCircle size={14} className="spin" />
                    ) : (
                      <RefreshCw size={14} />
                    )}
                    获取列表
                  </button>
                </div>
                <datalist id="available-model-ids">
                  {models.map((id) => (
                    <option key={id} value={id} />
                  ))}
                </datalist>
              </label>
              <label className="local-model-choice">
                <input
                  type="checkbox"
                  checked={config.allow_private}
                  onChange={(e) => update("allow_private", e.target.checked)}
                />
                <span>
                  连接本地 / 企业内网服务
                  <small>
                    允许访问本机或内网模型地址；请仅填写你信任的服务。
                  </small>
                </span>
              </label>
              <details className="model-advanced">
                <summary>
                  高级设置
                  <ChevronDown size={15} />
                </summary>
                <div className="model-form-grid">
                  <label>
                    <span>超时（秒）</span>
                    <input
                      type="number"
                      min={5}
                      max={600}
                      value={config.timeout}
                      onChange={(e) =>
                        update("timeout", Number(e.target.value))
                      }
                    />
                  </label>
                  <label>
                    <span>输出上限（tokens）</span>
                    <input
                      type="number"
                      min={64}
                      max={32768}
                      value={config.max_output_tokens}
                      onChange={(e) =>
                        update("max_output_tokens", Number(e.target.value))
                      }
                    />
                  </label>
                </div>
                {["openai_chat", "azure_chat"].includes(config.protocol) && (
                  <label className="model-field">
                    <span>输出额度参数</span>
                    <select
                      aria-label="输出额度参数"
                      value={config.token_parameter}
                      onChange={(e) =>
                        update("token_parameter", e.target.value)
                      }
                    >
                      <option value="auto">自动匹配厂商</option>
                      <option value="max_completion_tokens">
                        max_completion_tokens
                      </option>
                      <option value="max_tokens">max_tokens</option>
                      <option value="omit">不发送额度参数</option>
                    </select>
                  </label>
                )}
                {config.protocol === "azure_chat" && (
                  <label className="model-field">
                    <span>Azure API 版本</span>
                    <input
                      aria-label="Azure API 版本"
                      value={config.api_version}
                      onChange={(e) => update("api_version", e.target.value)}
                      placeholder="填写资源支持的 API 版本"
                    />
                  </label>
                )}
                <label className="model-field">
                  <span>可选生成参数（JSON）</span>
                  <textarea
                    aria-label="模型高级参数"
                    rows={3}
                    value={parameters}
                    onChange={(e) => {
                      setParameters(e.target.value);
                      setTestResult("");
                    }}
                    spellCheck={false}
                  />
                </label>
                <p className="subtle">
                  可填写 temperature、top_p、reasoning_effort
                  等；需与厂商协议匹配。
                </p>
              </details>
              <div className="model-editor-actions">
                <button
                  className="secondary"
                  disabled={!config.base_url || !config.model}
                  onClick={() => perform("test")}
                >
                  {busy === "test" ? (
                    <LoaderCircle size={15} className="spin" />
                  ) : (
                    <FlaskConical size={15} />
                  )}
                  测试连接
                </button>
                <button
                  className="primary"
                  disabled={!config.base_url || !config.model || !config.name}
                  onClick={() => perform("save")}
                >
                  {busy === "save" && (
                    <LoaderCircle size={15} className="spin" />
                  )}
                  保存连接
                </button>
              </div>
            </fieldset>
            <p className="model-cost-note">
              测试会发送一次短请求，可能产生少量模型费用；不会自动启用或发送知识库资料。
            </p>
            {testResult && (
              <div role="status" className="model-feedback success">
                <CheckCircle2 size={16} />
                {testResult}
              </div>
            )}
            {success && (
              <div role="status" className="model-feedback">
                {success}
              </div>
            )}
            {error && (
              <div role="alert" className="model-feedback error">
                <AlertCircle size={16} />
                {error}
              </div>
            )}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <Dialog.Root
        open={!!confirmDelete}
        onOpenChange={(o) => !o && setConfirmDelete(null)}
      >
        <Dialog.Portal>
          <Dialog.Overlay className="overlay" />
          <Dialog.Content className="modal model-delete-dialog">
            <div className="modal-heading">
              <div>
                <Dialog.Title>删除此连接？</Dialog.Title>
                <Dialog.Description>
                  删除“{confirmDelete?.config.name}
                  ”及保存的密钥。若正在使用，问答将暂停，直到选择其他模型。会话记录会保留。
                </Dialog.Description>
              </div>
              <Dialog.Close className="icon-button" aria-label="关闭删除连接">
                <X size={20} />
              </Dialog.Close>
            </div>
            <div className="model-editor-actions">
              <Dialog.Close className="secondary">取消</Dialog.Close>
              <button className="primary" disabled={!!busy} onClick={remove}>
                确认删除
              </button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
