"use strict";
/**
 * Disposition de la vue graphe : où placer les étapes et par où faire passer les flèches.
 * Fonction pure, sans DOM ni couleur (testée par tests/js/graph-layout.test.js).
 *
 * C'est le seul fichier à remplacer pour confier la disposition à une bibliothèque (dagre…) :
 * il suffit de garder `layoutGraph(graph)` et la forme de son résultat, décrite plus bas.
 *
 * Principe (disposition en couches, de haut en bas) :
 *  1. les flèches qui remontent (retours de boucle) sont mises de côté ;
 *  2. chaque étape va dans la couche qui suit la plus basse de ses étapes précédentes ;
 *  3. une flèche qui saute des couches réserve une place dans chacune : elle ne passe jamais sur une étape ;
 *  4. l'ordre dans chaque couche est choisi pour réduire les croisements, puis les étapes sont alignées ;
 *  5. les retours de boucle contournent par la droite, chacun dans son couloir.
 */
const GRAPH_SIZES = {
  nodeWidth: 208,
  nodeHeight: 64,
  nodeGap: 36, // entre deux étapes d'une couche
  passGap: 18, // autour d'une flèche qui traverse une couche
  layerGap: 46, // entre deux couches
  wideLayerGap: 78, // … quand un libellé ou un retour de boucle passe entre elles
  laneGap: 22, // entre deux retours de boucle
  padding: 10,
  labelChars: 26, // au-delà, le libellé d'une flèche est coupé
  labelCharWidth: 6.4,
  labelHeight: 18,
};

/** Coupe un texte trop long avec « … ». */
const truncateText = (text, max) =>
  text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text;

/** Regroupe les flèches qui relient les deux mêmes étapes (ex. approuvé et refusé) : libellés joints par « ou ». */
function mergeParallelEdges(graph) {
  const ids = new Set(graph.nodes.map((node) => node.id));
  const merged = new Map();
  for (const edge of graph.edges) {
    if (!ids.has(edge.from) || !ids.has(edge.to)) continue;
    const key = JSON.stringify([edge.from, edge.to]);
    if (!merged.has(key))
      merged.set(key, { from: edge.from, to: edge.to, kinds: [], labels: [] });
    const group = merged.get(key);
    group.kinds.push(edge.kind);
    if (edge.label && !group.labels.includes(edge.label))
      group.labels.push(edge.label);
  }
  return [...merged.values()].map(({ labels, ...edge }) => ({
    ...edge,
    label: labels.join(" ou "),
  }));
}

/** Parcours en profondeur depuis la première étape : repère les retours (`edge.back`) et calcule les couches. */
function assignLayers(nodes, edges) {
  const outgoing = new Map(nodes.map((node) => [node.id, []]));
  edges.forEach((edge) => outgoing.get(edge.from).push(edge));
  const state = new Map(),
    finished = [];
  for (const root of nodes) {
    if (state.has(root.id)) continue;
    state.set(root.id, "open");
    const stack = [{ id: root.id, next: 0 }];
    while (stack.length) {
      const top = stack[stack.length - 1],
        edge = outgoing.get(top.id)[top.next++];
      if (!edge) {
        state.set(top.id, "done");
        finished.push(top.id);
        stack.pop();
      } else {
        edge.back = state.get(edge.to) == "open";
        if (!state.has(edge.to)) {
          state.set(edge.to, "open");
          stack.push({ id: edge.to, next: 0 });
        }
      }
    }
  }
  const layerOf = new Map(nodes.map((node) => [node.id, 0]));
  for (const id of finished.reverse())
    for (const edge of outgoing.get(id))
      if (!edge.back)
        layerOf.set(edge.to, Math.max(layerOf.get(edge.to), layerOf.get(id) + 1));
  return layerOf;
}

/** Nombre de croisements entre couches voisines. */
function countCrossings(layers) {
  let total = 0;
  for (const layer of layers) {
    const links = layer.flatMap((item) =>
      item.down.map((target) => [item.order, target.order]),
    );
    for (let i = 0; i < links.length; i++)
      for (let j = i + 1; j < links.length; j++)
        if ((links[i][0] - links[j][0]) * (links[i][1] - links[j][1]) < 0) total++;
  }
  return total;
}

/** Ordonne chaque couche selon la position moyenne des voisins, en gardant le meilleur ordre rencontré. */
function orderLayers(layers) {
  const number = (layer) => layer.forEach((item, i) => (item.order = i));
  layers.forEach(number);
  let best = layers.map((layer) => [...layer]),
    bestCrossings = countCrossings(layers);
  for (let pass = 0; pass < 8 && bestCrossings > 0; pass++) {
    const goingDown = pass % 2 == 0;
    for (const layer of goingDown ? layers : [...layers].reverse()) {
      const rank = new Map(
        layer.map((item) => {
          const near = goingDown ? item.up : item.down;
          return [
            item,
            near.length
              ? near.reduce((sum, other) => sum + other.order, 0) / near.length
              : item.order,
          ];
        }),
      );
      layer.sort((a, b) => rank.get(a) - rank.get(b));
      number(layer);
    }
    const crossings = countCrossings(layers);
    if (crossings < bestCrossings) {
      bestCrossings = crossings;
      best = layers.map((layer) => [...layer]);
    }
  }
  best.forEach(number);
  return best;
}

/**
 * Place les éléments d'une couche au plus près des positions voulues sans les faire se toucher
 * (moindres carrés sous contrainte d'ordre : les éléments trop proches sont regroupés et déplacés ensemble).
 */
function placeLayer(layer, wanted, sizes) {
  const offsets = [0];
  for (let i = 1; i < layer.length; i++) {
    const gap =
      layer[i].node && layer[i - 1].node ? sizes.nodeGap : sizes.passGap;
    offsets.push(
      offsets[i - 1] + (layer[i - 1].width + layer[i].width) / 2 + gap,
    );
  }
  const blocks = [];
  layer.forEach((item, i) => {
    const weight = wanted[i].weight;
    let block = { sum: (wanted[i].x - offsets[i]) * weight, weight, count: 1 };
    while (blocks.length) {
      const previous = blocks[blocks.length - 1];
      if (previous.sum / previous.weight <= block.sum / block.weight) break;
      blocks.pop();
      block = {
        sum: previous.sum + block.sum,
        weight: previous.weight + block.weight,
        count: previous.count + block.count,
      };
    }
    blocks.push(block);
  });
  let i = 0;
  for (const block of blocks)
    for (let k = 0; k < block.count; k++, i++)
      layer[i].x = block.sum / block.weight + offsets[i];
}

/** Abscisses : chaque élément se rapproche de ses voisins du dessus, puis du dessous, plusieurs fois. */
function assignColumns(layers, sizes) {
  layers.forEach((layer) =>
    placeLayer(layer, layer.map(() => ({ x: 0, weight: 1 })), sizes),
  );
  for (let pass = 0; pass < 13; pass++) {
    const goingDown = pass % 2 == 0;
    for (const layer of goingDown ? layers : [...layers].reverse()) {
      const wanted = layer.map((item) => {
        const near = goingDown ? item.up : item.down;
        if (!near.length) return { x: item.x, weight: 0.5 };
        // une flèche longue reste droite : le lien entre deux passages compte davantage
        const weights = near.map((other) => (item.node || other.node ? 1 : 6)),
          weight = weights.reduce((sum, w) => sum + w, 0);
        return {
          x: near.reduce((sum, other, i) => sum + other.x * weights[i], 0) / weight,
          weight,
        };
      });
      placeLayer(layer, wanted, sizes);
    }
  }
}

/** Ligne brisée aux angles arrondis (retours de boucle). */
function roundedPath(points, radius) {
  let path = `M${points[0].join(",")}`;
  for (let i = 1; i < points.length - 1; i++) {
    const [x, y] = points[i],
      towards = ([px, py]) => {
        const length = Math.hypot(px - x, py - y) || 1,
          r = Math.min(radius, length / 2);
        return [x + ((px - x) / length) * r, y + ((py - y) / length) * r];
      };
    path += ` L${towards(points[i - 1]).join(",")} Q${x},${y} ${towards(points[i + 1]).join(",")}`;
  }
  return `${path} L${points[points.length - 1].join(",")}`;
}

/** Position le long d'une courbe de Bézier verticale (tangentes verticales aux deux bouts). */
const curvePoint = ([x1, y1], [x2, y2], t) => {
  const bend = (y2 - y1) / 2,
    u = 1 - t,
    mix = (a, b, c, d) =>
      u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d;
  return [mix(x1, x1, x2, x2), mix(y1, y1 + bend, y2 - bend, y2)];
};

/** Aire commune à deux rectangles { x, y, width, height } (coin en haut à gauche). */
const overlapArea = (a, b) =>
  Math.max(0, Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x)) *
  Math.max(0, Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y));

/**
 * Dispose un graphe `{ nodes: [{ id }], edges: [{ from, to, kind, label }] }` (celui de `Portal.graph`).
 *
 * Résultat, en pixels :
 *   { width, height,
 *     nodes: [{ id, x, y, width, height }],            x, y : coin en haut à gauche
 *     edges: [{ from, to, kinds, back,
 *               path,                                  attribut `d` d'un <path> SVG
 *               arrow: [x, y],                         pointe de la flèche, qui arrive toujours par le haut
 *               label: { text, full, x, y, width, height } | null }] }
 */
function layoutGraph(graph, options) {
  const sizes = { ...GRAPH_SIZES, ...options },
    { nodeWidth, nodeHeight, laneGap, padding } = sizes;
  if (!graph.nodes.length) return { width: 0, height: 0, nodes: [], edges: [] };
  const edges = mergeParallelEdges(graph).map((edge) => {
    const text = truncateText(edge.label, sizes.labelChars);
    return {
      ...edge,
      text,
      labelWidth: text ? text.length * sizes.labelCharWidth + 12 : 0,
    };
  });
  const layerOf = assignLayers(graph.nodes, edges);

  // éléments de chaque couche : les étapes, et les passages réservés aux flèches longues
  let layers = Array.from({ length: Math.max(...layerOf.values()) + 1 }, () => []);
  const items = new Map();
  for (const node of graph.nodes) {
    const item = { node, width: nodeWidth, up: [], down: [] };
    items.set(node.id, item);
    layers[layerOf.get(node.id)].push(item);
  }
  const link = (a, b) => {
    a.down.push(b);
    b.up.push(a);
  };
  for (const edge of edges) {
    if (edge.back) continue;
    edge.chain = [];
    let previous = items.get(edge.from);
    for (let layer = layerOf.get(edge.from) + 1; layer < layerOf.get(edge.to); layer++) {
      const pass = {
        node: null,
        width: edge.chain.length ? 8 : Math.max(8, edge.labelWidth),
        up: [],
        down: [],
      };
      layers[layer].push(pass);
      edge.chain.push(pass);
      link(previous, pass);
      previous = pass;
    }
    link(previous, items.get(edge.to));
  }
  layers = orderLayers(layers);
  assignColumns(layers, sizes);
  const wide = new Set(); // intervalles à élargir, désignés par la couche qui les précède
  for (const edge of edges) {
    if (edge.back) wide.add(layerOf.get(edge.from)).add(layerOf.get(edge.to) - 1);
    else if (edge.text) wide.add(layerOf.get(edge.from));
  }
  const tops = [0];
  for (let layer = 0; layer < layers.length; layer++)
    tops.push(
      tops[layer] + nodeHeight + (wide.has(layer) ? sizes.wideLayerGap : sizes.layerGap),
    );
  const topOf = (layer) => tops[layer],
    bottomOf = (layer) => tops[layer] + nodeHeight;

  // points d'attache : au centre, étalés quand plusieurs flèches partent d'une étape ou y arrivent
  const spread = (list, xOf, assign) => {
    const step = Math.min(30, (nodeWidth * 0.45) / Math.max(1, list.length - 1));
    [...list]
      .sort((a, b) => xOf(a) - xOf(b))
      .forEach((edge, i) => assign(edge, (i - (list.length - 1) / 2) * step));
  };
  const forward = edges.filter((edge) => !edge.back);
  for (const [id, item] of items) {
    spread(
      forward.filter((edge) => edge.from == id),
      (edge) => (edge.chain[0] || items.get(edge.to)).x,
      (edge, dx) => (edge.startX = item.x + dx),
    );
    spread(
      forward.filter((edge) => edge.to == id),
      (edge) => (edge.chain[edge.chain.length - 1] || items.get(edge.from)).x,
      (edge, dx) => (edge.endX = item.x + dx),
    );
  }

  const nodeBoxes = graph.nodes.map(({ id }) => ({
    id,
    x: items.get(id).x - nodeWidth / 2,
    y: topOf(layerOf.get(id)),
    width: nodeWidth,
    height: nodeHeight,
  }));

  // flèches descendantes : une courbe par intervalle entre couches, un trait droit à travers les couches
  for (const edge of forward) {
    const first = layerOf.get(edge.from);
    let from = [edge.startX, bottomOf(first)];
    edge.path = `M${from.join(",")}`;
    edge.candidates = [];
    [...edge.chain.map((pass) => pass.x), edge.endX].forEach((x, i, all) => {
      const to = [x, topOf(first + i + 1)],
        bend = (to[1] - from[1]) / 2;
      edge.path += ` C${from[0]},${from[1] + bend} ${to[0]},${to[1] - bend} ${to.join(",")}`;
      for (const t of [0.55, 0.65, 0.45, 0.72, 0.35, 0.28])
        edge.candidates.push(curvePoint(from, to, t));
      if (i < all.length - 1) {
        from = [x, bottomOf(first + i + 1)];
        edge.path += ` L${from.join(",")}`;
        edge.candidates.push([x, (to[1] + from[1]) / 2]);
      }
    });
    edge.arrow = [edge.endX, topOf(layerOf.get(edge.to))];
  }

  // retours de boucle : sortie par le bas, montée dans un couloir à droite, entrée par le haut
  const lanes = [];
  const back = edges
    .filter((edge) => edge.back)
    .sort(
      (a, b) =>
        layerOf.get(a.from) - layerOf.get(a.to) - (layerOf.get(b.from) - layerOf.get(b.to)),
    );
  for (const edge of back) {
    const bottom = layerOf.get(edge.from),
      top = layerOf.get(edge.to),
      half = Math.max(laneGap / 2, edge.labelWidth / 2 + 6);
    let clear = -Infinity;
    for (const layer of layers.slice(top, bottom + 1))
      for (const item of layer) clear = Math.max(clear, item.x + item.width / 2);
    for (const lane of lanes)
      if (lane.top <= bottom && lane.bottom >= top) clear = Math.max(clear, lane.right);
    const x = clear + laneGap / 2 + half,
      shift = (lanes.length % 4) * 6,
      startX = items.get(edge.from).x + nodeWidth * 0.28,
      endX = items.get(edge.to).x + nodeWidth * 0.28,
      startY = bottomOf(bottom),
      endY = topOf(top);
    lanes.push({ top, bottom, right: x + half });
    edge.points = [
      [startX, startY],
      [startX, startY + 12 + shift],
      [x, startY + 12 + shift],
      [x, endY - 20 - shift],
      [endX, endY - 20 - shift],
      [endX, endY],
    ];
    edge.path = roundedPath(edge.points, 9);
    edge.arrow = [endX, endY];
    edge.candidates = [0.5, 0.35, 0.65, 0.2, 0.8].map((t) => [
      x,
      startY + (endY - startY) * t,
    ]);
  }

  // libellés : première position libre le long de la flèche, sinon la moins gênante
  const labelBoxes = [];
  for (const edge of edges) {
    edge.box = null;
    if (!edge.text) continue;
    let bestCost = Infinity;
    for (const [x, y] of edge.candidates) {
      const box = {
        x: x - edge.labelWidth / 2,
        y: y - sizes.labelHeight / 2,
        width: edge.labelWidth,
        height: sizes.labelHeight,
      };
      const cost = [...nodeBoxes, ...labelBoxes].reduce(
        (sum, other) => sum + overlapArea(box, other),
        0,
      );
      if (cost < bestCost) {
        bestCost = cost;
        edge.box = box;
      }
      if (!cost) break;
    }
    labelBoxes.push(edge.box);
  }

  // cadre : tout est décalé pour commencer à `padding`
  const xs = [],
    ys = [];
  for (const box of [...nodeBoxes, ...labelBoxes]) {
    xs.push(box.x, box.x + box.width);
    ys.push(box.y, box.y + box.height);
  }
  for (const layer of layers) for (const item of layer) xs.push(item.x);
  for (const edge of back)
    for (const [x, y] of edge.points) {
      xs.push(x);
      ys.push(y);
    }
  const round = (value) => Math.round(value * 10) / 10,
    dx = padding - Math.min(...xs),
    dy = padding - Math.min(...ys),
    movePath = (path) =>
      path.replace(
        /(-?[\d.]+(?:e-?\d+)?),(-?[\d.]+(?:e-?\d+)?)/g,
        (_, x, y) => `${round(+x + dx)},${round(+y + dy)}`,
      ),
    moveBox = (box) => ({ ...box, x: round(box.x + dx), y: round(box.y + dy) });
  return {
    width: Math.ceil(Math.max(...xs) + dx + padding),
    height: Math.ceil(Math.max(...ys) + dy + padding),
    nodes: nodeBoxes.map(moveBox),
    edges: edges.map((edge) => ({
      from: edge.from,
      to: edge.to,
      kinds: edge.kinds,
      back: edge.back,
      path: movePath(edge.path),
      arrow: [round(edge.arrow[0] + dx), round(edge.arrow[1] + dy)],
      label: edge.box && {
        ...moveBox(edge.box),
        text: edge.text,
        full: edge.label,
      },
    })),
  };
}

if (typeof module !== "undefined" && module.exports)
  module.exports = { GRAPH_SIZES, layoutGraph, truncateText };
