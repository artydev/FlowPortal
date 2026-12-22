"use strict";
/**
 * Vue graphe : dessin SVG d'un workflow, dans le panneau (suivi en direct) et dans le
 * résultat d'un lancement (chemin parcouru).
 * Les positions viennent de `layoutGraph` (graph-layout.js), les données de `portal_graph` (Python).
 */
/** État d'une étape → pictogramme (l'état ne repose jamais sur la couleur seule). */
const GRAPH_STATE_ICONS = {
  run: "▶",
  ok: "✓",
  err: "✕",
  wait: "⏸",
  skip: "–",
  stop: "■",
};
/** Statut enregistré d'une étape (runs.jsonl) → état affiché, le même que pendant un lancement. */
const RECORDED_STEP_STATES = {
  ok: "ok",
  error: "err",
  rejected: "wait",
  cancelled: "stop",
  skipped: "skip",
};
/** Contour d'une étape selon sa forme : rectangle, hexagone (décision) ou gélule (fin). */
function graphNodeOutline(shape, width, height) {
  if (shape != "decision") {
    const radius = shape == "end" ? height / 2 : 10;
    return html`<rect class="graph-node-shape" width="${width}" height="${height}" rx="${radius}"/>`;
  }
  const point = 14;
  return html`<path class="graph-node-shape" d="M${point},0 H${width - point} L${width},${height / 2} L${width - point},${height} H${point} L0,${height / 2} Z"/>`;
}
/** Une étape : icône, libellé sur deux lignes au plus, id et type ; au survol, le texte complet. */
function graphNodeSvg(node, box, { inLoop, visits }) {
  const typeLabel = STEP_TYPE_LABELS[node.type] || node.type,
    lines = wrapText(node.label, 20, 2),
    details = node.label == node.id ? typeLabel : `${node.id} · ${typeLabel}`,
    firstLine = lines.length == 1 ? 28 : 21;
  return html`
    <g class="graph-node${inLoop ? " is-loop" : ""}" data-graph-node="${node.id}" transform="translate(${box.x},${box.y})">
      <title>${`${node.label}\n${node.id} · ${typeLabel}${node.max_visits == null ? "" : `\n${node.max_visits} passages au plus`}`}</title>
      ${graphNodeOutline(node.shape, box.width, box.height)}
      <text class="graph-node-icon" x="27" y="${box.height / 2 + 6}">${node.icon}</text>
      ${lines.map((line, i) => html`<text class="graph-node-label" x="44" y="${firstLine + i * 15}">${line}</text>`)}
      <text class="graph-node-details" x="44" y="${firstLine + lines.length * 15 + 1}">${truncateText(details, 23)}</text>
      ${
        node.max_visits == null
          ? ""
          : html`<g class="graph-badge" transform="translate(16,0)"><rect y="-8" width="48" height="16" rx="8"/><text x="24" y="4">max ${node.max_visits}</text></g>`
      }
      ${
        visits > 1
          ? html`<g class="graph-badge is-visits" transform="translate(16,${box.height})"><rect y="-8" width="34" height="16" rx="8"/><text x="17" y="4">×${visits}</text></g>`
          : ""
      }
      <g class="graph-state" transform="translate(${box.width - 18},0)"><circle r="10"/><text y="4"></text></g>
    </g>
  `;
}
/**
 * Dessine le graphe dans `container`.
 * @param {object} graph      résultat de `Portal.graph` : { nodes, edges, cycles }
 * @param {object} stepStates { id d'étape: "run" | "ok" | "err" | "wait" | "skip" | "stop" }
 * @param {string[]} path     chemin d'un lancement passé : ses flèches sont surlignées, le reste s'efface
 * @param {object[]} steps    étapes de ce lancement : la raison d'un choix (étape route) s'affiche au survol de sa flèche
 */
function renderGraph(container, graph, stepStates, path, steps = []) {
  const layout = layoutGraph(graph),
    nodesById = new Map(graph.nodes.map((node) => [node.id, node])),
    loopOf = new Map(graph.cycles.flatMap((ids, i) => ids.map((id) => [id, i]))),
    skipped = Object.keys(stepStates).filter((id) => stepStates[id] == "skip"),
    taken = path && findPathEdges(graph, path, skipped),
    visits = countVisits(path || []);
  const edges = layout.edges.map((edge) => {
    const [x, y] = edge.arrow,
      inLoop = loopOf.has(edge.from) && loopOf.get(edge.from) === loopOf.get(edge.to),
      isTaken = taken && taken.some(([from, to]) => from == edge.from && to == edge.to),
      reasons =
        edge.kinds.includes("route")
          ? describeRouteReasons(steps.find((step) => step.id == edge.from), edge.to)
          : [];
    return {
      isTaken,
      svg: html`
        <g class="graph-edge${inLoop ? " is-loop" : ""}${taken ? (isTaken ? " is-path" : " is-off") : ""}">
          ${reasons.length ? html`<title>${reasons.join("\n")}</title><path class="graph-edge-hover" d="${edge.path}"/>` : ""}
          <path class="graph-edge-line" d="${edge.path}"/>
          <path class="graph-edge-arrow" d="M${x},${y} l-5,-9 h10 Z"/>
          ${
            edge.label
              ? html`<g><title>${[edge.label.full, ...reasons].join("\n")}</title><rect x="${edge.label.x}" y="${edge.label.y}" width="${edge.label.width}" height="${edge.label.height}" rx="5"/><text x="${edge.label.x + edge.label.width / 2}" y="${edge.label.y + edge.label.height / 2 + 4}">${edge.label.text}</text></g>`
              : ""
          }
        </g>
      `,
    };
  });
  // les flèches du chemin sont dessinées en dernier, au-dessus des autres
  edges.sort((a, b) => !!a.isTaken - !!b.isTaken);
  container.innerHTML = html`
    <div class="graph-scroll" tabindex="0" role="group" aria-label="Graphe du workflow">
      <svg class="graph-svg" viewBox="0 0 ${layout.width} ${layout.height}" width="${layout.width}" height="${layout.height}" style="min-width:${Math.round(layout.width * 0.72)}px" role="img" aria-label="${graph.nodes.length} étapes, ${graph.edges.length} liens. ${describeLoops(graph).join(" ")}">
        ${edges.map((edge) => edge.svg)}
        ${layout.nodes.map((box) =>
          graphNodeSvg(nodesById.get(box.id), box, {
            inLoop: loopOf.has(box.id),
            visits: visits.get(box.id) || 0,
          }),
        )}
      </svg>
    </div>
    ${describeLoops(graph).map((text) => html`<p class="hint-text graph-loop-note">↻ ${text}</p>`)}
  `;
  updateGraphStates(container, stepStates, !!path);
}
/** Met à jour l'état des étapes sans redessiner ; `fadeOthers` efface celles qui n'ont pas été exécutées. */
function updateGraphStates(container, stepStates, fadeOthers) {
  container.querySelectorAll("[data-graph-node]").forEach((element) => {
    const state = stepStates[element.dataset.graphNode] || "";
    for (const name of Object.keys(GRAPH_STATE_ICONS))
      element.classList.toggle(`is-${name}`, name == state);
    element.classList.toggle("is-off", !!fadeOthers && !state);
    element.querySelector(".graph-state text").textContent =
      GRAPH_STATE_ICONS[state] || "";
  });
}

/* ── panneau du workflow ───────────────────────────────────────────── */
// Onglet affiché sous les actions du panneau, gardé d'un workflow à l'autre.
let panelTab = "etapes";
/** Affiche l'onglet « Étapes » ou « Graphe » ; le graphe est relu à chaque fois, le YAML a pu changer. */
async function selectPanelTab(tab) {
  panelTab = tab;
  for (const name of ["etapes", "graphe"]) {
    $(`#tab-${name}`).setAttribute("aria-selected", name == tab);
    $(`#panel-${name}`).hidden = name != tab;
  }
  if (tab != "graphe") return;
  const container = $("#panel-graphe"),
    filename = appState.currentWorkflow.filename,
    result = await callBackend("portal_graph", filename);
  if (!container.isConnected) return; // panneau reconstruit entre-temps
  if (!result.ok) {
    container.innerHTML = html`<div class="message-box">${result.error}</div>`;
    return;
  }
  const liveRun = appState.liveRun;
  renderGraph(
    container,
    result,
    liveRun && liveRun.filename == filename ? liveRun.stepStates : {},
  );
}

/* ── résultat d'un lancement ───────────────────────────────────────── */
/** Onglet « Graphe » d'un lancement passé : état des étapes et chemin parcouru, sur le YAML actuel. */
async function renderRunGraph(container, run) {
  const result = await callBackend("portal_graph", run.file);
  if (shownRun !== run || runDetailTab != "graph") return;
  if (!result.ok) {
    container.innerHTML = html`<div class="empty-state">${result.error}</div>`;
    return;
  }
  const stepStates = Object.fromEntries(
      run.steps.map((step) => [step.id, RECORDED_STEP_STATES[step.status] || ""]),
    ),
    changed =
      JSON.stringify(run.steps.map((step) => String(step.id))) !=
      JSON.stringify(result.nodes.map((node) => node.id));
  container.innerHTML = html`
    ${changed ? html`<div class="message-box is-warning">Les étapes de ce workflow ont changé depuis ce lancement : le graphe montre la version actuelle.</div>` : ""}
    ${run.path ? html`<p class="hint-text">Chemin parcouru : ${formatPath(run.path)}</p>` : html`<p class="hint-text">Ce lancement date d'avant l'enregistrement du chemin : seul l'état des étapes est affiché.</p>`}
    <div id="run-graph"></div>
  `;
  renderGraph($("#run-graph"), result, stepStates, run.path, run.steps);
}
