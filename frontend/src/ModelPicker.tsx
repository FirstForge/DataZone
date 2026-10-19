import { useEffect, useRef, useState } from "react";
import * as Dropdown from "@radix-ui/react-dropdown-menu";
import {
  Check,
  ChevronDown,
  RefreshCw,
  Settings,
  LoaderCircle,
} from "lucide-react";
import { api } from "./api";
export type ModelChoice = { profile_id: string; name: string; model: string };
type Choices = {
  choices: ModelChoice[];
  can_manage: boolean;
  active_id: string | null;
  needs_refresh: string[];
};
export default function ModelPicker({
  spaceId,
  defaultLabel,
  value,
  onChange,
  onSettings,
}: {
  spaceId: number;
  defaultLabel: string;
  value: ModelChoice | null;
  onChange: (c: ModelChoice | null) => void;
  onSettings: () => void;
}) {
  const [state, setState] = useState<Choices | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const alive = useRef(true),
    refreshing = useRef(false);
  useEffect(() => {
    alive.current = true;
    setState(null);
    return () => {
      alive.current = false;
    };
  }, [spaceId]);
  async function load(refresh = false) {
    if (refreshing.current) return;
    refreshing.current = true;
    setBusy(true);
    setError("");
    try {
      let d = await api<Choices>(`/spaces/${spaceId}/model-choices`);
      if (d.can_manage && (refresh || d.needs_refresh.length)) {
        const ids = refresh
          ? [...new Set(d.choices.map((c) => c.profile_id))]
          : d.needs_refresh;
        for (const id of ids)
          d = await api<Choices>(
            `/spaces/${spaceId}/model-profiles/${id}/models`,
            {},
            "POST",
          );
      }
      if (alive.current) setState(d);
    } catch (e) {
      if (alive.current) {
        setError((e as Error).message);
        try {
          setState(await api<Choices>(`/spaces/${spaceId}/model-choices`));
        } catch {}
      }
    } finally {
      refreshing.current = false;
      if (alive.current) setBusy(false);
    }
  }
  return (
    <Dropdown.Root onOpenChange={(o) => o && load()}>
      <Dropdown.Trigger className="model-quick-entry" aria-label="切换问答模型">
        {value?.model || defaultLabel}
        <ChevronDown size={11} />
      </Dropdown.Trigger>
      <Dropdown.Portal>
        <Dropdown.Content
          className="menu composer-model-menu"
          side="top"
          align="end"
          sideOffset={10}
        >
          <Dropdown.Label>本次提问使用的模型</Dropdown.Label>
          <Dropdown.Item onSelect={() => onChange(null)}>
            <span>空间默认 · {defaultLabel}</span>
            {!value && <Check size={14} className="push" />}
          </Dropdown.Item>
          <Dropdown.Separator />
          <div className="model-choice-scroll">
            {state?.choices.map((c) => (
              <Dropdown.Item
                key={c.profile_id + ":" + c.model}
                onSelect={() => onChange(c)}
              >
                <div>
                  <span>{c.model}</span>
                  <small>{c.name}</small>
                </div>
                {value?.profile_id === c.profile_id &&
                  value.model === c.model && (
                    <Check size={14} className="push" />
                  )}
              </Dropdown.Item>
            ))}
          </div>
          {busy && (
            <div className="picker-status">
              <LoaderCircle size={13} className="spin" />
              正在获取模型列表…
            </div>
          )}
          {error && (
            <div className="picker-status picker-error" role="alert">
              {error}
            </div>
          )}
          {state?.can_manage && (
            <Dropdown.Item
              disabled={busy}
              onSelect={(e) => {
                e.preventDefault();
                load(true);
              }}
            >
              <RefreshCw size={15} />
              刷新模型列表
            </Dropdown.Item>
          )}
          <Dropdown.Separator />
          <Dropdown.Item onSelect={onSettings}>
            <Settings size={15} />
            模型与 API 设置
          </Dropdown.Item>
        </Dropdown.Content>
      </Dropdown.Portal>
    </Dropdown.Root>
  );
}
