import { test } from "node:test";
import assert from "node:assert/strict";
import { prepareGraph, type GraphData } from "../src/graph-model.ts";
const data: GraphData = {
  nodes: [
    "地球",
    "月球",
    "火星",
    "火卫一",
    "火卫二",
    "太阳",
    "生命",
    "液态水",
  ].map((label, i) => ({ data: { id: String(i), label } })),
  edges: [
    [0, 1, "earth"],
    [2, 3, "mars"],
    [2, 4, "mars"],
    [2, 5, "mars"],
    [0, 6, "earth"],
    [0, 7, "earth"],
  ].map(([source, target, doc], i) => ({
    data: {
      id: String(i),
      source: String(source),
      target: String(target),
      label: "关联",
      document_id: String(doc),
      title: String(doc),
      evidence: "已审核原文",
    },
  })),
  source_count: 2,
};
test("mini graph prioritizes an entity in the current question over global degree", () => {
  const view = prepareGraph(data, true, {
    question: "月球是什么？",
    documentIds: ["earth"],
  });
  assert.equal(view.root, "1");
  assert.equal(view.contextual, true);
  assert(view.nodes.some((n) => n.data.label === "地球"));
  assert(!view.nodes.some((n) => n.data.label === "火星"));
  assert(
    view.edges.every((e) =>
      data.edges.some(
        (original) => JSON.stringify(original) === JSON.stringify(e),
      ),
    ),
  );
});
test("citations guide mini graph; unrelated questions fall back to an honest overview", () => {
  const view = prepareGraph(data, true, {
    question: "概括一下",
    documentIds: ["mars"],
  });
  assert.equal(view.root, "2");
  assert.equal(view.contextual, true);
  assert(view.edges.every((e) => e.data.document_id === "mars"));
  assert.equal(
    prepareGraph(data, true, { question: "无匹配内容", documentIds: [] })
      .contextual,
    false,
  );
});
test("full graph preserves all authorized facts and never mutates API data", () => {
  const before = JSON.stringify(data),
    view = prepareGraph(data, false);
  assert.equal(view.nodes.length, data.nodes.length);
  assert.deepEqual(view.edges, data.edges);
  assert.equal(JSON.stringify(data), before);
  assert(
    view.nodes.every(
      (n) => Number.isFinite(n.position.x) && Number.isFinite(n.position.y),
    ),
  );
});
test("mini caps neighbors, handles empty and single-node graphs", () => {
  const wide = {
    ...data,
    edges: data.nodes
      .slice(1)
      .map((n, i) => ({
        ...data.edges[0],
        data: {
          ...data.edges[0].data,
          id: String(i),
          source: "0",
          target: n.data.id,
        },
      })),
  };
  const view = prepareGraph(wide, true);
  assert.equal(view.nodes.length, 6);
  const ids = new Set(view.nodes.map((n) => n.data.id));
  assert(
    view.edges.every((e) => ids.has(e.data.source) && ids.has(e.data.target)),
  );
  assert.equal(
    prepareGraph({ nodes: [], edges: [], source_count: 0 }, true).nodes.length,
    0,
  );
  assert.equal(
    prepareGraph({ nodes: [data.nodes[0]], edges: [], source_count: 0 }, true)
      .nodes.length,
    1,
  );
});
