export type GraphNode = {
  data: { id: string; label: string };
  position?: { x: number; y: number };
};
export type GraphEdge = {
  data: {
    id: string;
    source: string;
    target: string;
    label: string;
    document_id: string;
    title: string;
    evidence: string;
  };
};
export type GraphData = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  source_count: number;
};
export type GraphContext = { question: string; documentIds: string[] };

/** Derive presentation only from authorized server data. Never infer new facts. */
export function prepareGraph(
  data: GraphData,
  mini: boolean,
  context?: GraphContext,
) {
  const degree = new Map(data.nodes.map((n) => [n.data.id, 0]));
  data.edges.forEach((e) =>
    [e.data.source, e.data.target].forEach((id) =>
      degree.set(id, (degree.get(id) || 0) + 1),
    ),
  );
  const mentioned = new Set(
    data.nodes
      .filter((n) => context?.question.includes(n.data.label))
      .map((n) => n.data.id),
  );
  const cited = new Set(context?.documentIds || []);
  const relevantEdges = data.edges.filter(
    (e) =>
      cited.has(e.data.document_id) ||
      mentioned.has(e.data.source) ||
      mentioned.has(e.data.target),
  );
  const contextual = mini && relevantEdges.length > 0;
  const availableEdges = contextual ? relevantEdges : data.edges;
  const localDegree = new Map<string, number>();
  availableEdges.forEach((e) =>
    [e.data.source, e.data.target].forEach((id) =>
      localDegree.set(id, (localDegree.get(id) || 0) + 1),
    ),
  );
  const ranked = [...data.nodes].sort(
    (a, b) =>
      Number(mentioned.has(b.data.id)) - Number(mentioned.has(a.data.id)) ||
      (localDegree.get(b.data.id) || 0) - (localDegree.get(a.data.id) || 0) ||
      a.data.id.localeCompare(b.data.id),
  );
  const root = ranked[0]?.data.id;
  let nodes = data.nodes,
    edges = data.edges;
  if (mini && root) {
    const adjacent = availableEdges.filter(
      (e) => e.data.source === root || e.data.target === root,
    );
    const neighbours = [
      ...new Set(
        adjacent.map((e) =>
          e.data.source === root ? e.data.target : e.data.source,
        ),
      ),
    ]
      .sort(
        (a, b) =>
          Number(mentioned.has(b)) - Number(mentioned.has(a)) ||
          (degree.get(b) || 0) - (degree.get(a) || 0) ||
          a.localeCompare(b),
      )
      .slice(0, 5);
    const selected = new Set([root, ...neighbours]);
    nodes = data.nodes.filter((n) => selected.has(n.data.id));
    edges = availableEdges.filter(
      (e) => selected.has(e.data.source) && selected.has(e.data.target),
    );
  }
  const ordered = [...nodes].sort((a, b) =>
    a.data.id === root
      ? -1
      : b.data.id === root
        ? 1
        : a.data.id.localeCompare(b.data.id),
  );
  return {
    root,
    contextual,
    edges: edges.map((e) => ({ ...e, data: { ...e.data } })),
    nodes: ordered.map((n, i) => {
      const angle = i * 2.3999632297;
      const radius = i === 0 ? 0 : (mini ? 95 : 100) * Math.sqrt(i);
      const hub = (degree.get(n.data.id) || 0) > 2;
      return {
        data: {
          ...n.data,
          size:
            n.data.id === root
              ? mini
                ? 27
                : 36
              : hub
                ? mini
                  ? 17
                  : 24
                : mini
                  ? 10
                  : 14,
        },
        classes:
          n.data.id === root ? "core-node" : hub ? "hub-node" : "leaf-node",
        position: { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius },
      };
    }),
  };
}
