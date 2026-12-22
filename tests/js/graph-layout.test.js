"use strict";
// Tests de la disposition de la vue graphe : `node --test tests/js/graph-layout.test.js` (aucune dépendance).
// Ils vérifient des propriétés (rien ne se chevauche…), pas des coordonnées : ils restent valables avec une autre disposition.
const test = require("node:test");
const assert = require("node:assert/strict");
const { layoutGraph, truncateText } = require("../../ui/graph-layout.js");

const graph = (ids, links) => ({
  nodes: ids.map((id) => ({ id })),
  edges: links.map(([from, to, label = "", kind = "next"]) => ({ from, to, label, kind })),
});
const overlap = (a, b) =>
  a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;

/** Points d'un chemin SVG fait de M, L, C et Q (coordonnées absolues). */
function samplePath(path) {
  const points = [];
  let current = null;
  for (const [, command, body] of path.matchAll(/([MLCQ])([^MLCQ]*)/g)) {
    const n = body.trim().split(/[\s,]+/).map(Number);
    assert.ok(n.every(Number.isFinite), `chemin invalide : ${path}`);
    const controls = [current];
    for (let i = 0; i < n.length; i += 2) controls.push([n[i], n[i + 1]]);
    if (command != "M")
      for (let t = 0; t <= 1; t += 0.05) {
        let level = controls;
        while (level.length > 1)
          level = level.slice(1).map((p, i) => [
            level[i][0] * (1 - t) + p[0] * t,
            level[i][1] * (1 - t) + p[1] * t,
          ]);
        points.push(level[0]);
      }
    current = controls[controls.length - 1];
  }
  return points;
}

/** Propriétés communes à toute disposition correcte. */
function checkLayout(source) {
  const layout = layoutGraph(source);
  assert.deepEqual(layout.nodes.map((n) => n.id), source.nodes.map((n) => n.id));
  const inside = (x, y) => x >= 0 && y >= 0 && x <= layout.width && y <= layout.height;
  layout.nodes.forEach((a, i) => {
    assert.ok(inside(a.x, a.y) && inside(a.x + a.width, a.y + a.height), `${a.id} hors cadre`);
    layout.nodes.slice(i + 1).forEach((b) => assert.ok(!overlap(a, b), `${a.id} chevauche ${b.id}`));
  });
  const byId = new Map(layout.nodes.map((n) => [n.id, n]));
  for (const edge of layout.edges) {
    const target = byId.get(edge.to);
    assert.equal(edge.arrow[1], target.y, "la flèche arrive en haut de l'étape");
    assert.ok(edge.arrow[0] > target.x && edge.arrow[0] < target.x + target.width);
    if (!edge.back) assert.ok(byId.get(edge.from).y < target.y, `${edge.from} → ${edge.to} descend`);
    for (const [x, y] of samplePath(edge.path)) {
      assert.ok(inside(x, y), `${edge.from} → ${edge.to} sort du cadre`);
      for (const n of layout.nodes)
        assert.ok(
          !(x > n.x + 1 && x < n.x + n.width - 1 && y > n.y + 1 && y < n.y + n.height - 1),
          `${edge.from} → ${edge.to} passe sur ${n.id}`,
        );
    }
    if (edge.label)
      for (const n of layout.nodes) assert.ok(!overlap(edge.label, n), `libellé « ${edge.label.text} » sur ${n.id}`);
  }
  const labels = layout.edges.map((e) => e.label).filter(Boolean);
  labels.forEach((a, i) =>
    labels.slice(i + 1).forEach((b) => assert.ok(!overlap(a, b), `« ${a.text} » sur « ${b.text} »`)),
  );
  return layout;
}

test("suite simple : une colonne droite", () => {
  const layout = checkLayout(graph(["a", "b", "c"], [["a", "b"], ["b", "c"]]));
  assert.equal(new Set(layout.nodes.map((n) => n.x)).size, 1);
});

test("trois branches qui se rejoignent, avec libellés", () => {
  const layout = checkLayout(
    graph(["statut", "surveiller", "escalade", "fin"], [
      ["statut", "escalade", "statut = ROUGE"], ["statut", "surveiller", "statut = ORANGE"],
      ["statut", "fin", "sinon"], ["surveiller", "fin"], ["escalade", "fin"],
    ]),
  );
  assert.equal(layout.edges.filter((e) => e.label).length, 3);
  assert.ok(layout.edges.every((e) => !e.back));
});

test("retours de boucle : imbriqués, et une étape sur elle-même", () => {
  const layout = checkLayout(
    graph(["a", "b", "c", "d", "fin"], [
      ["a", "b"], ["b", "c"], ["c", "b", "refusé"], ["c", "d"], ["d", "a", "sinon"], ["d", "d", "encore"], ["d", "fin"],
    ]),
  );
  assert.deepEqual(
    layout.edges.filter((e) => e.back).map((e) => [e.from, e.to]),
    [["c", "b"], ["d", "a"], ["d", "d"]],
  );
});

test("deux flèches entre les mêmes étapes n'en font qu'une", () => {
  const layout = checkLayout(
    graph(["ask", "fin"], [["ask", "fin", "approuvé", "approve"], ["ask", "fin", "refusé", "reject"]]),
  );
  assert.equal(layout.edges.length, 1);
  assert.equal(layout.edges[0].label.full, "approuvé ou refusé");
  assert.deepEqual(layout.edges[0].kinds, ["approve", "reject"]);
});

test("étape inaccessible, flèche vers une étape absente, graphe vide", () => {
  const layout = checkLayout(graph(["a", "seule", "fin"], [["a", "fin"], ["a", "absente"]]));
  assert.equal(layout.edges.length, 1);
  assert.deepEqual(layoutGraph({ nodes: [], edges: [] }), { width: 0, height: 0, nodes: [], edges: [] });
});

test("le graphe donné n'est pas modifié", () => {
  const source = graph(["a", "b"], [["a", "b", "x"], ["b", "a"]]);
  const before = JSON.stringify(source);
  layoutGraph(source);
  assert.equal(JSON.stringify(source), before);
});

test("300 graphes tirés au hasard : rien ne se chevauche", () => {
  let seed = 7;
  const random = (n) => (seed = (seed * 48271) % 2147483647) % n;
  for (let round = 0; round < 300; round++) {
    const ids = Array.from({ length: 2 + random(14) }, (_, i) => `e${i}`),
      links = ids.slice(1).map((id, i) => [ids[i], id]);
    for (let k = random(ids.length); k > 0; k--)
      links.push([ids[random(ids.length)], ids[random(ids.length)]]);
    checkLayout(graph(ids, links));
  }
});

test("truncateText", () => {
  assert.equal(truncateText("court", 10), "court");
  assert.equal(truncateText("un texte trop long", 10), "un texte…");
});
