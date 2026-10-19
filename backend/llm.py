"""Provider-neutral text generation. No business permissions or secrets in this module."""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit, urlunsplit, quote
import ipaddress
import socket
import json
import httpx
from pydantic import BaseModel, Field, model_validator

Protocol = Literal[
    "openai_chat", "openai_responses", "anthropic", "gemini", "ollama", "azure_chat"
]
Auth = Literal["bearer", "api-key", "x-api-key", "x-goog-api-key", "none"]
PROTOCOLS = {
    "openai_chat": "OpenAI Chat Completions",
    "openai_responses": "OpenAI Responses",
    "anthropic": "Anthropic Messages",
    "gemini": "Google Gemini",
    "ollama": "Ollama 原生",
    "azure_chat": "Azure 部署版 Chat",
}
# Model IDs deliberately remain editable: availability depends on each account.
PRESETS = [
    {
        "id": "openai",
        "name": "OpenAI",
        "protocol": "openai_responses",
        "base_url": "https://api.openai.com/v1",
        "auth": "bearer",
        "hint": "支持 Responses 与 Chat Completions；填写账户可用的模型 ID。",
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "protocol": "openai_chat",
        "base_url": "https://api.deepseek.com",
        "auth": "bearer",
        "hint": "也可选择 Anthropic 协议并使用官方对应地址。",
    },
    {
        "id": "zhipu",
        "name": "智谱 GLM",
        "protocol": "openai_chat",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "auth": "bearer",
        "hint": "按量 API 与 Coding 套餐的地址、授权范围可能不同。",
    },
    {
        "id": "mimo",
        "name": "小米 MiMo",
        "protocol": "openai_chat",
        "base_url": "https://api.xiaomimimo.com/v1",
        "auth": "api-key",
        "hint": "按量 API；Token Plan 需使用专属地址和密钥，勿混用。",
    },
    {
        "id": "mimo_plan",
        "name": "MiMo Token Plan",
        "protocol": "openai_chat",
        "base_url": "https://token-plan-cn.xiaomimimo.com/v1",
        "auth": "api-key",
        "hint": "使用套餐的 tp / ttp 密钥；请核对套餐允许的使用范围。",
    },
    {
        "id": "qwen",
        "name": "阿里云百炼 · 千问",
        "protocol": "openai_chat",
        "base_url": "",
        "auth": "bearer",
        "hint": "从百炼控制台复制所在地域、业务空间对应的兼容 API 地址。",
    },
    {
        "id": "kimi",
        "name": "月之暗面 Kimi",
        "protocol": "openai_chat",
        "base_url": "https://api.moonshot.cn/v1",
        "auth": "bearer",
        "hint": "国际站使用独立密钥与 api.moonshot.ai 地址。",
    },
    {
        "id": "siliconflow",
        "name": "硅基流动",
        "protocol": "openai_chat",
        "base_url": "https://api.siliconflow.cn/v1",
        "auth": "bearer",
        "hint": "模型 ID 包含厂商前缀，可读取账户模型列表。",
    },
    {
        "id": "doubao",
        "name": "火山方舟 · 豆包",
        "protocol": "openai_chat",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "auth": "bearer",
        "hint": "按控制台要求填写 Model ID 或接入点 ID。",
    },
    {
        "id": "openrouter",
        "name": "OpenRouter",
        "protocol": "openai_chat",
        "base_url": "https://openrouter.ai/api/v1",
        "auth": "bearer",
        "hint": "统一接入多家模型，使用 OpenRouter 账户密钥。",
    },
    {
        "id": "anthropic",
        "name": "Anthropic Claude",
        "protocol": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "auth": "x-api-key",
        "hint": "原生 Messages 协议，支持 Bearer 或 x-api-key。",
    },
    {
        "id": "gemini",
        "name": "Google Gemini",
        "protocol": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "auth": "x-goog-api-key",
        "hint": "Google AI Studio 原生 generateContent 接口。",
    },
    {
        "id": "azure",
        "name": "Azure OpenAI",
        "protocol": "openai_chat",
        "base_url": "",
        "auth": "api-key",
        "hint": "新版地址以 /openai/v1 结尾；旧接口选择 Azure 部署协议并填写 API 版本。",
    },
    {
        "id": "ollama",
        "name": "Ollama 本地模型",
        "protocol": "ollama",
        "base_url": "http://127.0.0.1:11434",
        "auth": "none",
        "allow_private": True,
        "hint": "模型需先在 Ollama 安装；可读取已安装模型。",
    },
    {
        "id": "lmstudio",
        "name": "LM Studio / vLLM",
        "protocol": "openai_chat",
        "base_url": "http://127.0.0.1:1234/v1",
        "auth": "none",
        "allow_private": True,
        "hint": "先启动本地兼容 API 服务；地址可按实际端口修改。",
    },
    {
        "id": "custom",
        "name": "自定义兼容服务",
        "protocol": "openai_chat",
        "base_url": "",
        "auth": "bearer",
        "hint": "支持兼容网关、私有部署与其他厂商。协议与认证方式需匹配。",
    },
]


class ModelError(Exception):
    """Deliberately contains a safe, user-facing error without provider response bodies."""


class Connection(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    provider: str = Field(default="custom", max_length=40)
    protocol: Protocol = "openai_chat"
    base_url: str = Field(min_length=1, max_length=1600)
    model: str = Field(default="", max_length=240)
    auth: Auth = "bearer"
    allow_private: bool = False
    timeout: int = Field(default=120, ge=5, le=600)
    max_output_tokens: int = Field(default=2048, ge=64, le=32768)
    token_parameter: Literal["auto", "max_tokens", "max_completion_tokens", "omit"] = (
        "auto"
    )
    api_version: str = Field(default="", max_length=50, pattern=r"^[\w.\-]*$")
    parameters: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_configuration(self):
        self.name = self.name.strip()
        self.model = self.model.strip()
        if not self.name:
            raise ValueError("请填写连接名称")
        raw = self.base_url.strip().rstrip("/")
        u = urlsplit(raw)
        if (
            u.scheme not in ["https", "http"]
            or not u.hostname
            or u.username
            or u.password
            or u.query
            or u.fragment
        ):
            raise ValueError("基础地址须为 HTTP(S) 地址，不能包含账号、查询参数或片段")
        if u.scheme == "http" and not self.allow_private:
            raise ValueError("HTTP 仅适用于明确启用的本地/内网服务")
        if u.hostname == "169.254.169.254":
            raise ValueError("不能连接云平台元数据地址")
        try:
            address = ipaddress.ip_address(u.hostname)
        except ValueError:
            address = None
        if address and not address.is_global and not self.allow_private:
            raise ValueError("内网地址需要明确启用本地/内网服务")
        if address and (
            address.is_link_local or address.is_multicast or address.is_unspecified
        ):
            raise ValueError("不支持此目标地址")
        for suffix in ["/chat/completions", "/responses", "/messages", "/api/chat"]:
            if raw.endswith(suffix):
                raw = raw[: -len(suffix)]
                break
        # /v1 is explicit for Messages; compatibility gateways may use other prefixes.
        self.base_url = raw
        allowed = {
            "temperature",
            "top_p",
            "reasoning_effort",
            "thinking",
            "enable_thinking",
            "seed",
            "presence_penalty",
            "frequency_penalty",
        }
        if set(self.parameters) - allowed:
            raise ValueError("高级参数包含未支持字段")
        protocol_fields = {
            "openai_chat": allowed,
            "azure_chat": allowed,
            "openai_responses": {"temperature", "top_p", "reasoning_effort"},
            "anthropic": {"temperature", "top_p", "thinking"},
            "gemini": {"temperature", "top_p", "seed"},
            "ollama": {"temperature", "top_p", "seed"},
        }
        if set(self.parameters) - protocol_fields[self.protocol]:
            raise ValueError("所选协议不支持这些高级参数，请删除或更换协议")
        for key, value in self.parameters.items():
            if key in {"temperature", "top_p", "presence_penalty", "frequency_penalty"}:
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    raise ValueError("采样参数必须是数字")
                low, high = (
                    (0, 1)
                    if key == "top_p"
                    else (-2, 2)
                    if key in {"presence_penalty", "frequency_penalty"}
                    else (0, 2)
                )
                if not low <= value <= high:
                    raise ValueError("采样参数超出允许范围")
            elif key == "reasoning_effort":
                if value not in [
                    "none",
                    "minimal",
                    "low",
                    "medium",
                    "high",
                    "xhigh",
                    "max",
                ]:
                    raise ValueError("不支持的推理强度")
            elif key == "enable_thinking" and not isinstance(value, bool):
                raise ValueError("enable_thinking 必须为布尔值")
            elif key == "seed" and (
                not isinstance(value, int) or isinstance(value, bool)
            ):
                raise ValueError("seed 必须为整数")
            elif key == "thinking":
                if (
                    not isinstance(value, dict)
                    or set(value) - {"type", "budget_tokens"}
                    or value.get("type") not in ["enabled", "disabled", "adaptive"]
                ):
                    raise ValueError("thinking 仅支持 type 和 budget_tokens")
                budget = value.get("budget_tokens")
                if budget is not None and (
                    not isinstance(budget, int)
                    or isinstance(budget, bool)
                    or budget < 1024
                    or budget >= self.max_output_tokens
                ):
                    raise ValueError("思考预算至少 1024 且必须小于输出上限")
        if len(json.dumps(self.parameters)) > 4000:
            raise ValueError("高级参数过大")
        return self


@dataclass
class Generation:
    text: str
    model: str
    usage: dict


def build_request(
    c: Connection, secret: str, system: str, messages: list[dict], testing=False
):
    if not c.model:
        raise ModelError("请填写模型 ID，或先获取模型列表")
    if c.auth != "none" and not secret:
        raise ModelError("请先填写 API 密钥")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if c.auth == "bearer":
        headers["Authorization"] = "Bearer " + secret
    elif c.auth != "none":
        headers[c.auth] = secret
    limit = c.max_output_tokens
    params = {}
    if c.protocol in ["openai_chat", "azure_chat"]:
        body = {
            "messages": [{"role": "system", "content": system}] + messages,
            "stream": False,
            **c.parameters,
        }
        if c.protocol == "azure_chat":
            if not c.api_version:
                raise ModelError("Azure 旧部署协议需要填写 API 版本")
            url = (
                c.base_url
                + "/openai/deployments/"
                + quote(c.model, safe="")
                + "/chat/completions"
            )
            params = {"api-version": c.api_version}
        else:
            url = c.base_url + "/chat/completions"
            body["model"] = c.model
        parameter = c.token_parameter
        if parameter == "auto":
            parameter = (
                "max_completion_tokens"
                if c.provider in ["openai", "azure", "mimo", "mimo_plan"]
                else "max_tokens"
            )
        if parameter != "omit":
            body[parameter] = limit
    elif c.protocol == "openai_responses":
        url = c.base_url + "/responses"
        body = {
            "model": c.model,
            "instructions": system,
            "input": messages,
            "max_output_tokens": limit,
            "store": False,
        }
        body.update(
            {k: v for k, v in c.parameters.items() if k in ["temperature", "top_p"]}
        )
        if "reasoning_effort" in c.parameters:
            body["reasoning"] = {"effort": c.parameters["reasoning_effort"]}
    elif c.protocol == "anthropic":
        url = c.base_url + "/messages"
        headers["anthropic-version"] = "2023-06-01"
        body = {
            "model": c.model,
            "system": system,
            "messages": messages,
            "max_tokens": limit,
            "stream": False,
        }
        body.update(
            {
                k: v
                for k, v in c.parameters.items()
                if k in ["temperature", "top_p", "thinking"]
            }
        )
    elif c.protocol == "gemini":
        model = c.model.removeprefix("models/")
        url = c.base_url + "/models/" + quote(model, safe="") + ":generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {
                    "role": "model" if m["role"] == "assistant" else "user",
                    "parts": [{"text": m["content"]}],
                }
                for m in messages
            ],
            "generationConfig": {"maxOutputTokens": limit},
        }
        body["generationConfig"].update(
            {k: v for k, v in c.parameters.items() if k in ["temperature", "seed"]}
        )
        if "top_p" in c.parameters:
            body["generationConfig"]["topP"] = c.parameters["top_p"]
    else:
        url = c.base_url + "/api/chat"
        body = {
            "model": c.model,
            "messages": [{"role": "system", "content": system}] + messages,
            "stream": False,
            "options": {
                "num_predict": limit,
                **{
                    k: v
                    for k, v in c.parameters.items()
                    if k in ["temperature", "top_p", "seed"]
                },
            },
        }
    return url, headers, body, params


def parse_response(protocol: str, data: dict, requested_model: str) -> Generation:
    try:
        if data.get("error"):
            raise ModelError("服务返回错误，请检查模型与参数设置")
        if protocol in ["openai_chat", "azure_chat"]:
            content = data["choices"][0]["message"].get("content")
            if isinstance(content, list):
                content = "".join(
                    x.get("text", "") for x in content if x.get("type") == "text"
                )
            text = content or ""
            usage = data.get("usage", {})
        elif protocol == "openai_responses":
            text = "".join(
                p.get("text", "")
                for item in data.get("output", [])
                if item.get("type") == "message"
                for p in item.get("content", [])
                if p.get("type") == "output_text"
            )
            usage = data.get("usage", {})
        elif protocol == "anthropic":
            text = "".join(
                p.get("text", "")
                for p in data.get("content", [])
                if p.get("type") == "text"
            )
            usage = data.get("usage", {})
        elif protocol == "gemini":
            text = "".join(
                p.get("text", "")
                for p in data["candidates"][0]["content"].get("parts", [])
                if not p.get("thought")
            )
            usage = data.get("usageMetadata", {})
        else:
            text = data["message"].get("content", "")
            usage = {
                k: data[k] for k in ["prompt_eval_count", "eval_count"] if k in data
            }
        if not isinstance(text, str) or not text.strip():
            raise ModelError(
                "接口已响应，但未返回正文；请检查模型权限、输出额度或安全过滤"
            )
        return Generation(
            text.strip(),
            str(data.get("model") or data.get("modelVersion") or requested_model),
            usage,
        )
    except ModelError:
        raise
    except (KeyError, IndexError, TypeError):
        raise ModelError("返回结构与所选协议不匹配，请核对协议和基础地址") from None


def request_json(
    method,
    url,
    headers,
    body=None,
    params=None,
    *,
    allow_private=False,
    timeout=120,
    transport=None,
):
    """Pin DNS to an approved address; redirects and environment proxy forwarding disabled."""
    original = urlsplit(url)
    if transport is None:
        try:
            ips = list(
                dict.fromkeys(
                    x[4][0]
                    for x in socket.getaddrinfo(
                        original.hostname,
                        original.port or (443 if original.scheme == "https" else 80),
                        type=socket.SOCK_STREAM,
                    )
                )
            )
        except OSError:
            raise ModelError("无法解析模型服务地址，请检查基础地址或网络") from None
        benchmark = ipaddress.ip_network("198.18.0.0/15")
        if ips and all(ipaddress.ip_address(ip) in benchmark for ip in ips):
            try:
                r = httpx.get(
                    "https://dns.google/resolve",
                    params={
                        "name": original.hostname,
                        "type": "A",
                        "edns_client_subnet": "0.0.0.0/0",
                    },
                    timeout=10,
                )
                r.raise_for_status()
                ips = [
                    a["data"] for a in r.json().get("Answer", []) if a.get("type") == 1
                ]
            except Exception:
                raise ModelError("无法解析模型服务地址，请检查网络或 DNS") from None
        if not ips:
            raise ModelError("模型服务域名没有可连接的地址")
        addresses = [ipaddress.ip_address(ip) for ip in ips]
        if any(
            ip.is_link_local or ip.is_multicast or ip.is_unspecified for ip in addresses
        ):
            raise ModelError("不能连接该目标地址")
        if not allow_private and any(not ip.is_global for ip in addresses):
            raise ModelError("该地址解析为内网地址，需要显式启用本地/内网服务")
        ip = ips[0]
        host = ("[" + ip + "]") if ":" in ip else ip
        if original.port:
            host += ":" + str(original.port)
        url = urlunsplit((original.scheme, host, original.path, original.query, ""))
        headers = {**headers, "Host": original.netloc}
    try:
        with httpx.Client(
            timeout=httpx.Timeout(timeout, connect=min(15, timeout)),
            transport=transport,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            with client.stream(
                method,
                url,
                headers=headers,
                json=body,
                params=params or {},
                extensions={"sni_hostname": original.hostname},
            ) as res:
                status = res.status_code
                errors = {
                    401: "密钥认证失败，请检查密钥和认证方式",
                    403: "此账户无权调用该服务或模型，请核对地区与授权范围",
                    404: "接口或模型不存在，请核对基础地址、模型 ID 与协议",
                    429: "模型调用受到限流或额度不足，请检查账户用量",
                }
                if status >= 300:
                    raise ModelError(
                        errors.get(
                            status,
                            "模型服务暂不可用"
                            if status >= 500
                            else "模型参数不被接受，请核对模型与高级选项",
                        )
                        + f"（HTTP {status}）"
                    )
                data = b""
                for chunk in res.iter_bytes():
                    data += chunk
                    if len(data) > 4 * 1024 * 1024:
                        raise ModelError("模型响应超过大小限制")
                return json.loads(data)
    except ModelError:
        raise
    except httpx.TimeoutException:
        raise ModelError("模型响应超时，可检查网络或适当提高超时设置") from None
    except (httpx.HTTPError, OSError, ValueError):
        raise ModelError("无法安全连接模型服务，请检查地址、网络及 TLS 证书") from None


def generate(
    c: Connection,
    secret: str,
    system: str,
    messages: list[dict],
    testing=False,
    transport=None,
) -> Generation:
    url, headers, body, params = build_request(c, secret, system, messages, testing)
    return parse_response(
        c.protocol,
        request_json(
            "POST",
            url,
            headers,
            body,
            params,
            allow_private=c.allow_private,
            timeout=c.timeout,
            transport=transport,
        ),
        c.model,
    )


def list_models(c: Connection, secret: str, transport=None):
    if c.protocol == "azure_chat":
        raise ModelError(
            "Azure 旧部署接口请手填部署名称；API Key 无法读取管理面的部署列表"
        )
    headers = {"Accept": "application/json"}
    if c.auth == "bearer":
        headers["Authorization"] = "Bearer " + secret
    elif c.auth != "none":
        headers[c.auth] = secret
    if c.auth != "none" and not secret:
        raise ModelError("请先填写 API 密钥")
    if c.protocol == "anthropic":
        headers["anthropic-version"] = "2023-06-01"
    path = "/api/tags" if c.protocol == "ollama" else "/models"
    data = request_json(
        "GET",
        c.base_url + path,
        headers,
        allow_private=c.allow_private,
        timeout=min(c.timeout, 30),
        transport=transport,
    )
    if c.protocol == "ollama":
        result = [x.get("name", "") for x in data.get("models", [])]
    elif c.protocol == "gemini":
        result = [
            x.get("name", "").removeprefix("models/")
            for x in data.get("models", [])
            if "generateContent" in x.get("supportedGenerationMethods", [])
        ]
    else:
        result = [x.get("id", "") for x in data.get("data", [])]
    return sorted(set(str(x) for x in result if x))[:1000]
