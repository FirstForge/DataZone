import { useEffect, useRef, useState } from "react";
import cytoscape, { Core } from "cytoscape";
import fcose from "cytoscape-fcose";
import {
  Maximize2,
  Minimize2,
  Minus,
  Plus,
  RotateCcw,
  Network,
  Search,
  X,
  ArrowUpRight,
  LoaderCircle,
} from "lucide-react";
import { api } from "./api";
import { prepareGraph, type GraphData, type GraphContext } from "./graph-model";
cytoscape.use(fcose);
// Keep positions stable when switching views or themes; never persist graph contents.
const layoutPositions = new Map<
  string,
  Map<string, { x: number; y: number }>
>();
export type Fact = {
  document_id: string;
  title: string;
  evidence: string;
  label: string;
};
export function KnowledgeGraph({
  space,
  library,
  mini = false,
  refresh = 0,
  context,
  onFact,
}: {
  space: number;
  library: number | null;
  mini?: boolean;
  refresh?: number;
  context?: GraphContext;
  onFact: (f: Fact) => void;
}) {
  const el = useRef<HTMLDivElement>(null),
    cy = useRef<Core | null>(null);
  const [data, setData] = useState<GraphData | null>(null),
    [loading, setLoading] = useState(true),
    [error, setError] = useState("");
  const [selected, setSelected] = useState(""),
    [search, setSearch] = useState(""),
    [expanded, setExpanded] = useState(false);
  const [summary, setSummary] = useState({
    nodes: 0,
    edges: 0,
    contextual: false,
  });
  const callback = useRef(onFact);
  callback.current = onFact;
  const focus = useRef<(id: string) => void>(() => {});
  const contextKey = JSON.stringify(context || null);
  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    setData(null);
    setSelected("");
    setSearch("");
    api<GraphData>(
      `/spaces/${space}/graph${library ? "?library_id=" + library : ""}`,
    )
      .then((d) => {
        if (alive) setData(d);
      })
      .catch((e) => {
        if (alive) setError(e.message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [space, library, refresh]);
  useEffect(() => {
    if (!el.current || !data) return;
    const prepared = prepareGraph(data, mini, JSON.parse(contextKey));
    setSummary({
      nodes: prepared.nodes.length,
      edges: prepared.edges.length,
      contextual: prepared.contextual,
    });
    setSelected("");
    const light = document.documentElement.dataset.theme === "light";
    const ink = light ? "#343d48" : "#d2d9e1",
      blue = light ? "#4778b3" : "#98b8df";
    const layoutKey = JSON.stringify([
      space,
      library,
      mini,
      prepared.nodes.map((n) => n.data.id).sort(),
      prepared.edges.map((e) => [e.data.source, e.data.target]).sort(),
    ]);
    const cached = layoutPositions.get(layoutKey);
    if (cached)
      prepared.nodes.forEach((n) => {
        n.position = cached.get(n.data.id) || n.position;
      });
    const instance = cytoscape({
      container: el.current,
      elements: [...prepared.nodes, ...prepared.edges],
      minZoom: 0.18,
      maxZoom: 2.4,
      selectionType: "single",
      style: [
        {
          selector: "node",
          style: {
            "background-color": light ? "#b0bbc9" : "#778494",
            label: "data(label)",
            color: ink,
            "font-family":
              "-apple-system, BlinkMacSystemFont, PingFang SC, sans-serif",
            "font-size": mini ? 12 : 13,
            "text-valign": "bottom",
            "text-margin-y": 10,
            width: "data(size)",
            height: "data(size)",
            "border-width": 1.5,
            "border-color": light ? "#f5f7fa" : "#abb8c8",
            "border-opacity": 0.45,
            "text-background-color": light ? "#f8fafc" : "#202225",
            "text-background-opacity": 0.85,
            "text-background-padding": "3px",
            "text-background-shape": "roundrectangle",
            "text-max-width": "100px",
            "text-wrap": "ellipsis",
            "overlay-opacity": 0,
            "underlay-shape": "ellipse",
          },
        },
        {
          selector: ".core-node",
          style: {
            "background-color": blue,
            "border-color": light ? "#375c89" : "#c5daf2",
            "border-width": 2,
            "underlay-color": blue,
            "underlay-opacity": 0.1,
            "underlay-padding": mini ? 9 : 15,
            "font-weight": 600,
            "font-size": mini ? 13 : 15,
          },
        },
        {
          selector: ".hub-node",
          style: {
            "background-color": light ? "#7b94b1" : "#bdcbdc",
            "border-color": light ? "#e0e7f0" : "#dee7f3",
          },
        },
        {
          selector: "edge",
          style: {
            width: 1.2,
            "line-color": light ? "#c0ccda" : "#4c5b6f",
            "target-arrow-color": light ? "#9aaabd" : "#64778f",
            "target-arrow-shape": mini ? "none" : "triangle",
            "arrow-scale": 0.65,
            "curve-style": "bezier",
            "control-point-step-size": 40,
            label: "",
            "font-size": 11,
            color: ink,
            "text-rotation": "none",
            "text-background-color": light ? "#f8fafc" : "#202225",
            "text-background-opacity": 1,
            "text-background-padding": "5px",
            "text-background-shape": "roundrectangle",
            "overlay-opacity": 0,
          },
        },
        { selector: ".faded", style: { opacity: 0.16, "text-opacity": 0.25 } },
        {
          selector: "node.focused, node.hovered",
          style: {
            "border-color": blue,
            "border-width": 3,
            "underlay-color": blue,
            "underlay-opacity": 0.13,
            "underlay-padding": 9,
            color: light ? "#18283b" : "#f0f5fb",
          },
        },
        {
          selector: "edge.focused, edge.hovered",
          style: {
            width: 1.8,
            "line-color": blue,
            "target-arrow-color": blue,
            label: mini ? "" : "data(label)",
            "z-index": 5,
          },
        },
      ],
      layout: { name: "preset", fit: false },
    });
    cy.current = instance;
    // Spectral initialization improves the first layout; reuse positions on subsequent mounts.
    const layout: fcose.FcoseLayoutOptions = {
      name: "fcose",
      quality: "proof",
      randomize: !cached,
      animate: false,
      fit: false,
      nodeDimensionsIncludeLabels: true,
      nodeRepulsion: () => (mini ? 5500 : 10000),
      idealEdgeLength: () => (mini ? 85 : 130),
      edgeElasticity: () => 0.35,
      numIter: mini ? 1200 : 2200,
      gravity: 0.2,
      packComponents: false,
    };
    instance.layout(layout).run();
    if (layoutPositions.size > 24)
      layoutPositions.delete(layoutPositions.keys().next().value!);
    layoutPositions.set(
      layoutKey,
      new Map(instance.nodes().map((n) => [n.id(), { ...n.position() }])),
    );
    let active = "";
    const fit = () => {
      instance.resize();
      if (instance.nodes().length) {
        const visible =
          active && !mini
            ? instance.getElementById(active).closedNeighborhood()
            : instance.elements();
        instance.fit(visible, mini ? 35 : active ? 45 : 60);
        if (instance.zoom() > (mini ? 1.1 : 1.25))
          instance.zoom({
            level: mini ? 1.1 : 1.25,
            renderedPosition: {
              x: instance.width() / 2,
              y: instance.height() / 2,
            },
          });
      }
    };
    fit();
    function highlight(id: string, hovering = false) {
      const node = instance.getElementById(id);
      instance.elements().removeClass("faded focused hovered");
      if (node.empty()) return;
      const neighbourhood = node.closedNeighborhood();
      instance.elements().difference(neighbourhood).addClass("faded");
      node.addClass(hovering ? "hovered" : "focused");
      node.connectedEdges().addClass(hovering ? "hovered" : "focused");
    }
    focus.current = (id) => {
      active = id;
      setSelected(id);
      highlight(id);
      if (!mini) fit();
    };
    instance.on("dragfree", "node", () =>
      layoutPositions.set(
        layoutKey,
        new Map(instance.nodes().map((n) => [n.id(), { ...n.position() }])),
      ),
    );
    instance.on("tap", "node", (e) => focus.current(e.target.id()));
    instance.on("tap", "edge", (e) => {
      highlight(e.target.source().id());
      callback.current(e.target.data());
    });
    instance.on("tap", (e) => {
      if (e.target === instance) focus.current("");
    });
    instance.on("mouseover", "node", (e) => {
      highlight(e.target.id(), true);
      if (el.current) el.current.style.cursor = "pointer";
    });
    instance.on("mouseout", "node", () => {
      highlight(active);
      if (el.current) el.current.style.cursor = "grab";
    });
    instance.on("mouseover", "edge", (e) => e.target.addClass("hovered"));
    instance.on("mouseout", "edge", (e) => e.target.removeClass("hovered"));
    const observer = new ResizeObserver(() => fit());
    observer.observe(el.current);
    return () => {
      observer.disconnect();
      focus.current = () => {};
      instance.destroy();
      cy.current = null;
    };
  }, [data, mini, contextKey]);
  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setExpanded(false);
        focus.current("");
      }
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, []);
  const selectedNode = data?.nodes.find((n) => n.data.id === selected);
  const relations =
    data?.edges.filter(
      (e) => e.data.source === selected || e.data.target === selected,
    ) || [];
  function zoom(factor: number) {
    const c = cy.current;
    if (c)
      c.zoom({
        level: Math.min(c.maxZoom(), Math.max(c.minZoom(), c.zoom() * factor)),
        renderedPosition: { x: c.width() / 2, y: c.height() / 2 },
      });
  }
  return (
    <div
      className={
        "graph-container " +
        (mini ? "mini" : "") +
        (expanded ? " graph-expanded" : "")
      }
    >
      <div className="graph-stage">
        {!mini && !loading && !error && !!data?.nodes.length && (
          <div className="graph-topbar">
            <div className="graph-legend">
              <span className="legend-core" />
              核心节点
              <span className="legend-related" />
              关联知识
            </div>
            <div className="graph-search">
              <Search size={14} />
              <input
                aria-label="查找知识节点"
                placeholder="查找知识节点"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              {search && (
                <div className="graph-search-results">
                  {data.nodes
                    .filter((n) =>
                      n.data.label.toLowerCase().includes(search.toLowerCase()),
                    )
                    .slice(0, 8)
                    .map((n) => (
                      <button
                        key={n.data.id}
                        onClick={() => {
                          focus.current(n.data.id);
                          setSearch("");
                        }}
                      >
                        {n.data.label}
                        <ArrowUpRight size={12} />
                      </button>
                    ))}
                  {!data.nodes.some((n) =>
                    n.data.label.toLowerCase().includes(search.toLowerCase()),
                  ) && <span>未找到相关节点</span>}
                </div>
              )}
            </div>
          </div>
        )}
        <div
          ref={el}
          className="graph-canvas"
          role="img"
          aria-label={
            mini
              ? "当前会话的局部知识图谱"
              : "可拖动和缩放的知识图谱，亦可通过查找知识节点探索"
          }
        />
        {loading && (
          <div className="graph-empty">
            <LoaderCircle size={24} className="spin" />
            <span>正在连接知识关系</span>
          </div>
        )}
        {!loading && !error && !data?.nodes.length && (
          <div className="graph-empty">
            <Network size={32} />
            <span>资料整理后，关系将在这里连接</span>
          </div>
        )}
        {error && (
          <div className="graph-empty" role="alert">
            图谱暂不可用：{error}
          </div>
        )}
        {!loading &&
          !error &&
          !!data?.nodes.length &&
          (mini ? (
            <div className="graph-mini-status">
              <span className="graph-status-dot" />
              {selectedNode
                ? selectedNode.data.label
                : summary.contextual
                  ? "与当前会话相关"
                  : "知识库概览"}
              <span>· {summary.nodes} 个节点</span>
            </div>
          ) : (
            <div className="graph-bottom-bar">
              <span className="graph-hint">拖动探索 · 选择节点查看关系</span>
              <div className="graph-tools">
                <span>
                  {summary.nodes} 节点 · {summary.edges} 关系
                </span>
                <button
                  aria-label="放大图谱"
                  title="放大"
                  onClick={() => zoom(1.2)}
                >
                  <Plus size={16} />
                </button>
                <button
                  aria-label="缩小图谱"
                  title="缩小"
                  onClick={() => zoom(1 / 1.2)}
                >
                  <Minus size={16} />
                </button>
                <button
                  aria-label="重置图谱"
                  title="重置视图"
                  onClick={() => {
                    focus.current("");
                    cy.current?.fit(undefined, 80);
                  }}
                >
                  <RotateCcw size={15} />
                </button>
                <button
                  aria-label={expanded ? "退出专注查看" : "专注查看图谱"}
                  title={expanded ? "退出专注查看" : "专注查看"}
                  onClick={() => setExpanded(!expanded)}
                >
                  {expanded ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
                </button>
              </div>
            </div>
          ))}
      </div>
      {!mini && selectedNode && (
        <aside className="graph-detail" aria-label="节点关系详情">
          <header>
            <span>知识节点</span>
            <button aria-label="关闭节点详情" onClick={() => focus.current("")}>
              <X size={16} />
            </button>
          </header>
          <h3>{selectedNode.data.label}</h3>
          <p>{relations.length} 条关系 · 均有资料依据</p>
          <div className="graph-relation-list">
            {relations.map((e) => (
              <button key={e.data.id} onClick={() => callback.current(e.data)}>
                <span className="graph-relation-path">
                  {
                    data?.nodes.find((n) => n.data.id === e.data.source)?.data
                      .label
                  }
                  <span>{e.data.label} →</span>
                  {
                    data?.nodes.find((n) => n.data.id === e.data.target)?.data
                      .label
                  }
                </span>
                <span className="graph-relation-source">
                  {e.data.title}
                  <ArrowUpRight size={12} />
                </span>
              </button>
            ))}
          </div>
        </aside>
      )}
    </div>
  );
}
