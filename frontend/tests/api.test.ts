import { test } from "node:test";
import assert from "node:assert/strict";
import { api, ApiError, invalidateRequests } from "../src/api.ts";

test("private responses finishing after logout cannot populate the next account", async () => {
  const original = globalThis.fetch;
  let started!: () => void, finish!: () => void;
  const parsing = new Promise<void>((resolve) => {
    started = resolve;
  });
  const release = new Promise<void>((resolve) => {
    finish = resolve;
  });
  const response = new Response("{}");
  response.json = async () => {
    started();
    await release;
    return { private: "previous account" };
  };
  globalThis.fetch = async (_url, options) => {
    assert.equal(options?.credentials, "same-origin");
    assert.equal(new Headers(options?.headers).has("Authorization"), false);
    return response;
  };
  try {
    const result = api("/private");
    await parsing;
    invalidateRequests();
    finish();
    await assert.rejects(
      result,
      (e: unknown) => e instanceof ApiError && e.status === 401,
    );
  } finally {
    globalThis.fetch = original;
  }
});

test("expired protected calls notify the workspace, while a fresh login screen does not loop", async () => {
  const original = globalThis.fetch;
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "window");
  const target = new EventTarget();
  let events = 0;
  target.addEventListener("datazone-session-expired", () => {
    events++;
  });
  Object.defineProperty(globalThis, "window", {
    value: target,
    configurable: true,
  });
  globalThis.fetch = async () =>
    new Response(JSON.stringify({ detail: "请登录" }), { status: 401 });
  try {
    await assert.rejects(api("/bootstrap"), ApiError);
    assert.equal(events, 0);
    await assert.rejects(api("/spaces/1/overview"), ApiError);
    assert.equal(events, 1);
    await assert.rejects(
      api("/auth/login", { username: "wrong" }, "POST"),
      ApiError,
    );
    assert.equal(events, 1);
  } finally {
    globalThis.fetch = original;
    if (descriptor) Object.defineProperty(globalThis, "window", descriptor);
    else Reflect.deleteProperty(globalThis, "window");
  }
});
