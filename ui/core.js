"use strict";
/**
 * Cœur pur de FlowPortal : toute la logique qui ne touche ni au DOM, ni à Eel,
 * ni à l'état global `appState`.
 *
 * Règles du fichier :
 *  - une fonction reçoit des valeurs et renvoie une valeur ; elle ne modifie
 *    JAMAIS ses arguments (les « réducteurs » renvoient un nouvel objet, ou le
 *    même objet s'il n'y a rien à changer) ;
 *  - rien ne dépend de l'heure ou de la locale cachée : l'instant courant est un
 *    paramètre (`now`) ;
 *  - le fichier se charge comme un script classique dans la page (les fonctions
 *    deviennent globales pour `portal.js`) et sous Node via `require` pour les
 *    tests (`core.test.js`).
 *
 * `portal.js` reste la « coquille » : il lit `appState`, appelle ces fonctions,
 * range le résultat dans `appState` puis redessine.
 */

/* ── Formatage ─────────────────────────────────────────────────────────── */

/** Durée en secondes : « 3,2 s » puis « 2 min 05 s » à partir d'une minute. */
function formatDuration(seconds) {
  seconds = +seconds || 0;
  return seconds < 60
    ? `${seconds.toFixed(1).replace(".", ",")} s`
    : `${Math.floor(seconds / 60)} min ${String(Math.round(seconds % 60)).padStart(2, "0")} s`;
}

/**
 * Date ISO → « il y a 5 min », « hier »… (« jamais lancé » si vide).
 * @param {number} now instant de référence en ms (par défaut l'heure actuelle)
 */
function formatTimeAgo(isoDate, now = Date.now()) {
  if (!isoDate) return "jamais lancé";
  const elapsedSeconds = (now - new Date(isoDate)) / 1000;
  if (elapsedSeconds < 60) return "à l'instant";
  if (elapsedSeconds < 3600)
    return `il y a ${Math.floor(elapsedSeconds / 60)} min`;
  if (elapsedSeconds < 86400)
    return `il y a ${Math.floor(elapsedSeconds / 3600)} h`;
  if (elapsedSeconds < 172800) return "hier";
  return `il y a ${Math.floor(elapsedSeconds / 86400)} j`;
}

/** Date ISO → « jj/mm/aaaa hh:mm » (locale fr-FR, fuseau de la machine). */
function formatDateTime(isoDate) {
  if (!isoDate) return "";
  const date = new Date(isoDate);
  return `${date.toLocaleDateString("fr-FR")} ${date.toLocaleTimeString(
    "fr-FR",
    {
      hour: "2-digit",
      minute: "2-digit",
    },
  )}`;
}

/** Secondes entières → « mm:ss ». */
function formatClock(totalSeconds) {
  return `${String(Math.floor(totalSeconds / 60)).padStart(2, "0")}:${String(totalSeconds % 60).padStart(2, "0")}`;
}

/** Décalage dans le journal d'un lancement : « +2,5 s ». */
function formatOffset(seconds) {
  return `+${seconds.toFixed(1).replace(".", ",")} s`;
}

/** Met le mot au pluriel (simple « s ») si `count` est supérieur à 1 : plural(2, "étape") → « étapes ». */
function plural(count, word) {
  return count > 1 ? `${word}s` : word;
}

/**
 * Ligne de synthèse d'un lancement terminé (en-tête de l'écran de résultat).
 * @param {{started, duration, steps: {status}[], files: any[]}} run
 */
function describeRun(run) {
  const completed = run.steps.filter((step) => step.status == "ok").length;
  return `${run.resumed ? "Repris" : "Lancé"} le ${formatDateTime(run.started)} · durée ${formatDuration(run.duration)} · ${completed} ${plural(completed, "étape")} sur ${run.steps.length} ${plural(completed, "terminée")} · ${run.files.length} ${plural(run.files.length, "fichier")}`;
}

/** Classe CSS du bilan d'un lancement : "" (réussi), "stop" (refusé/arrêté) ou "bad" (échec). */
function runTone(status) {
  if (status == "ok") return "";
  return status == "rejected" || status == "cancelled" ? "stop" : "bad";
}

/* ── Liste des workflows ───────────────────────────────────────────────── */

/**
 * Workflows visibles selon le filtre et la recherche.
 *  - filter : "all" | "solo" (sans CSAgent) | clé de `workflow.tags` ("agent", "human", "mcp")
 *  - searchText : cherché (sans tenir compte de la casse) dans titre, description et nom de fichier
 */
function filterWorkflows(
  workflows,
  { searchText = "", filter = "all", category = "all" } = {},
) {
  const query = searchText.toLowerCase();
  return workflows.filter(
    (workflow) =>
      (filter == "all" ||
        (filter == "solo" ? !workflow.tags.agent : workflow.tags[filter])) &&
      (category == "all" ||
        (workflow.category || NO_CATEGORY) == category) &&
      `${workflow.title} ${workflow.description} ${workflow.category || ""} ${workflow.filename}`
        .toLowerCase()
        .includes(query),
  );
}

/* ── Catégories ────────────────────────────────────────────────────────── */

/** Valeur interne du filtre et clé de groupe pour les workflows sans `category:`. */
const NO_CATEGORY = "";
/** Libellé affiché pour les workflows sans catégorie. */
const NO_CATEGORY_LABEL = "Sans catégorie";

/**
 * Catégories présentes, triées sans tenir compte de la casse/des accents, avec
 * leur effectif : [{ name, count }]. « Sans catégorie » (name "") passe en dernier.
 * Deux écritures qui ne diffèrent que par la casse restent des catégories distinctes.
 */
function listCategories(workflows) {
  const counts = new Map();
  for (const workflow of workflows) {
    const name = workflow.category || NO_CATEGORY;
    counts.set(name, (counts.get(name) || 0) + 1);
  }
  return [...counts]
    .map(([name, count]) => ({ name, count }))
    .sort(
      (a, b) =>
        (a.name == NO_CATEGORY) - (b.name == NO_CATEGORY) ||
        a.name.localeCompare(b.name, "fr", { sensitivity: "base" }) ||
        (a.name < b.name ? -1 : a.name > b.name ? 1 : 0),
    );
}

/** Groupe des workflows par catégorie, dans l'ordre de `listCategories` : [{ name, workflows }]. */
function groupByCategory(workflows) {
  return listCategories(workflows).map(({ name }) => ({
    name,
    workflows: workflows.filter(
      (workflow) => (workflow.category || NO_CATEGORY) == name,
    ),
  }));
}

/**
 * Palette qualitative des catégories : 12 teintes espacées de 30°, rangées de façon que deux cases voisines
 * soient très éloignées (150°). Ce sont des teintes, pas des couleurs figées : le CSS applique saturation et
 * luminosité selon le thème (clair/sombre), donc aucune nuance pâle illisible.
 */
const CATEGORY_HUES = [20, 170, 320, 110, 260, 50, 200, 350, 140, 290, 80, 230];
/** Écart minimal voulu entre deux catégories affichées (degrés de teinte). */
const CATEGORY_MIN_HUE_GAP = 50;

const hueDistance = (a, b) => Math.min(Math.abs(a - b), 360 - Math.abs(a - b));

function hashName(name) {
  let hash = 0;
  for (const char of String(name)) hash = (hash * 31 + char.codePointAt(0)) >>> 0;
  return hash;
}

/**
 * Attribue une teinte de la palette à chaque catégorie : Map nom → teinte.
 * Chaque nom a une case préférée (hash du nom, donc stable) ; si sa teinte est trop proche d'une teinte déjà
 * attribuée (< CATEGORY_MIN_HUE_GAP) ou si la case est prise, on prend la suivante qui convient, sinon la plus
 * éloignée. Les noms sont traités dans l'ordre des points de code : le résultat ne dépend ni de l'ordre
 * d'arrivée ni de la langue. Garanties : jusqu'à 4 catégories, 50° d'écart au moins ; jusqu'à 12, jamais deux
 * fois la même teinte et 30° d'écart au moins ; au-delà la palette boucle (deux catégories partagent une teinte).
 */
function assignCategoryHues(names) {
  const sorted = [...new Set(names.map(String))].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  const takenSlots = new Set();
  const takenHues = [];
  const hues = new Map();
  for (const name of sorted) {
    const start = hashName(name) % CATEGORY_HUES.length;
    let chosen = -1;
    let chosenGap = -1;
    for (let step = 0; step < CATEGORY_HUES.length; step++) {
      const slot = (start + step) % CATEGORY_HUES.length;
      if (takenSlots.has(slot)) continue;
      const gap = Math.min(Infinity, ...takenHues.map((hue) => hueDistance(CATEGORY_HUES[slot], hue)));
      if (gap >= CATEGORY_MIN_HUE_GAP) { chosen = slot; break; }
      if (gap > chosenGap) { chosen = slot; chosenGap = gap; }
    }
    if (chosen < 0) chosen = start;                       // palette épuisée : on boucle
    takenSlots.add(chosen);
    takenHues.push(CATEGORY_HUES[chosen]);
    hues.set(name, CATEGORY_HUES[chosen]);
  }
  return hues;
}

let knownCategories = new Set();
let categoryHues = new Map();

/** Déclare les catégories présentes (liste COMPLÈTE des workflows, pas une liste filtrée) et recalcule les teintes. */
function setKnownCategories(workflows) {
  knownCategories = new Set(workflows.map((workflow) => workflow.category || NO_CATEGORY));
  categoryHues = assignCategoryHues([...knownCategories]);
}

/** Teinte (0–359) d'une catégorie : stable tant que l'ensemble des catégories ne change pas. */
function categoryHue(name) {
  const key = String(name);
  if (!categoryHues.has(key)) {          // catégorie pas encore déclarée : on l'ajoute
    knownCategories.add(key);
    categoryHues = assignCategoryHues([...knownCategories]);
  }
  return categoryHues.get(key);
}

/* ── Noms de fichiers ──────────────────────────────────────────────────── */

/** « mon-flux.yaml » → « mon-flux ». */
function stripYamlExtension(filename) {
  return filename.replace(/\.ya?ml$/i, "");
}

/**
 * Nom proposé pour une copie : « <nom>-copie », sinon « -copie-2 », « -copie-3 »…
 * jusqu'à un nom libre (comparaison sans tenir compte de la casse).
 */
function suggestCopyName(filename, existingFilenames) {
  const stem = stripYamlExtension(filename);
  const taken = new Set(existingFilenames.map((name) => name.toLowerCase()));
  let suggestion = `${stem}-copie`;
  for (let i = 2; taken.has(`${suggestion}.yaml`.toLowerCase()); i++)
    suggestion = `${stem}-copie-${i}`;
  return suggestion;
}

/**
 * Valide le nom saisi dans une boîte « nouveau / dupliquer / renommer ».
 * Règles : non vide ; extension .yaml ajoutée si absente ; en renommage, différent
 * de l'ancien nom ; jamais déjà pris (casse ignorée, le fichier renommé lui-même
 * est exclu).
 * @param {{existingFilenames: string[], mode: "new"|"dup"|"ren", currentFilename?: string}} context
 * @returns {{ok: true, filename: string} | {ok: false, message: string}}
 */
function validateFilename(
  rawName,
  { existingFilenames, mode, currentFilename },
) {
  let filename = rawName.trim();
  if (!filename) return { ok: false, message: "Donnez un nom au fichier." };
  if (!/\.ya?ml$/i.test(filename)) filename = `${filename}.yaml`;
  if (mode == "ren" && filename == currentFilename)
    return { ok: false, message: "Le nouveau nom est identique à l'ancien." };
  const lowered = filename.toLowerCase();
  const alreadyTaken = existingFilenames.some(
    (other) =>
      other.toLowerCase() == lowered &&
      !(mode == "ren" && other == currentFilename),
  );
  if (alreadyTaken)
    return {
      ok: false,
      message: `Un workflow porte déjà ce nom : « ${filename} ».`,
    };
  return { ok: true, filename };
}

/* ── Lancement en cours (liveRun) ──────────────────────────────────────── */
/*
 * Forme d'un lancement :
 *   { filename, running, stopping, stepStates: {idÉtape: état}, activities: {idÉtape: {thought, action}}, warnings: [],
 *     gate, runId, waitingStepId, renderedGate }
 *   états d'étape : run | ok | err | wait | skip | stop
 *   gate : null | { kind: "approval", message }
 *               | { kind: "input", prompt, def, required, voice }
 * `renderedGate` est un repère de rendu (voir `renderLiveRun`) : les réducteurs
 * le recopient sans le toucher.
 */

/** Lancement qui vient d'être accepté par le backend. */
function createLiveRun(filename) {
  return {
    filename,
    running: true,
    stopping: false,
    stepStates: {},
    warnings: [],
    gate: null,
    runId: null,
  };
}

/**
 * Passe l'étape en cours en « attente » et ouvre la porte (validation ou saisie). `stepId` départage
 * l'étape d'un sous-workflow et celle qui l'appelle, toutes deux en cours.
 */
function openGate(liveRun, stepId, gate) {
  const waitingStepId =
    liveRun.stepStates[stepId] == "run"
      ? stepId
      : Object.keys(liveRun.stepStates).find(
          (id) => liveRun.stepStates[id] == "run",
        );
  return {
    ...liveRun,
    stepStates: waitingStepId
      ? { ...liveRun.stepStates, [waitingStepId]: "wait" }
      : liveRun.stepStates,
    waitingStepId,
    gate,
  };
}

/**
 * Un sous-workflow ou des branches (étape parallel) démarrent : leurs étapes sont rangées sous
 * l'étape qui les lance, avec un id « appel/salut ». Un nouveau passage efface l'état du précédent.
 */
function startSubSteps(liveRun, stepId, steps) {
  const prefix = `${stepId}/`,
    withoutOld = (object) =>
      Object.fromEntries(
        Object.entries(object || {}).filter(([id]) => !id.startsWith(prefix)),
      );
  return {
    ...liveRun,
    stepStates: withoutOld(liveRun.stepStates),
    subSteps: {
      ...withoutOld(liveRun.subSteps),
      [stepId]: (steps || []).map((step) => ({
        id: prefix + step.id,
        type: step.type,
        label: step.description || step.id,
        ...(step.icon && { icon: step.icon, kind: step.kind }),
      })),
    },
  };
}

/** Arrêt : ce qui était en cours (plusieurs branches parfois) est marqué arrêté. */
function stopRunningSteps(liveRun) {
  return {
    ...liveRun,
    stepStates: Object.fromEntries(
      Object.entries(liveRun.stepStates).map(([id, state]) => [
        id,
        state == "run" ? "stop" : state,
      ]),
    ),
  };
}

/** Étapes des sous-workflows et branches lancés par `stepId`, à plat dans l'ordre d'affichage : [{id, type, label, depth}]. */
function listSubSteps(liveRun, stepId, depth = 1) {
  return ((liveRun.subSteps || {})[stepId] || []).flatMap((step) => [
    { ...step, depth },
    ...listSubSteps(liveRun, step.id, depth + 1),
  ]);
}

/** Résultat de `listSubSteps` d'une étape parallel, une liste par branche : la branche, puis ses propres étapes. */
function groupByBranch(subSteps) {
  const groups = [];
  for (const step of subSteps)
    step.depth == 1 ? groups.push([step]) : groups[groups.length - 1].push(step);
  return groups;
}

/**
 * Étape en échec à montrer : la dernière (les précédentes ont été tolérées par continue_on_error), et celle
 * du sous-workflow plutôt que celle qui l'appelle.
 */
function findFailedStep(steps) {
  const failed = (steps || []).filter((step) => step.status == "error").pop();
  return failed && (findFailedStep(failed.children) || failed);
}

/** Paramètres d'un outil de CSAgent qui disent sur quoi il travaille, du plus parlant au moins parlant. */
const TOOL_TARGET_KEYS = ["pattern", "query", "url", "path", "file", "cmd", "command", "name"];

/**
 * Texte d'un événement d'agent, sur une ligne : sa réflexion, l'outil qu'il utilise, ou un avertissement
 * (« en attente depuis 30s ») ; "" pour les autres événements.
 */
function describeAgentEvent(event) {
  const oneLine = (text) => String(text).replace(/\s+/g, " ").trim().slice(0, 500);
  if (event.type == "agent_thought" || event.type == "agent_warning")
    return oneLine(agentDataToText(event.data));
  if (event.type != "agent_call" || !event.data || !event.data.n) return "";
  let args = event.data.a;
  try {
    if (typeof args == "string") args = JSON.parse(args);
  } catch {
    args = null;
  }
  const key = TOOL_TARGET_KEYS.find((name) => args && args[name]);
  return oneLine(`🔧 ${event.data.n}${key ? ` · ${args[key]}` : ""}`);
}

/**
 * Activité d'un agent après un événement : { thought, action }. CSAgent envoie une réflexion et l'outil qui la suit au
 * même instant : l'outil ne remplace donc pas la réflexion, mais une nouvelle réflexion efface l'outil précédent.
 */
function nextActivity(activity, event) {
  const text = describeAgentEvent(event);
  if (!text) return activity;
  return event.type == "agent_thought"
    ? { thought: text, action: "" }
    : { thought: "", ...activity, action: text };
}

/** Ce que fait un agent encore au travail : sa dernière réflexion, puis son outil ; [] si l'étape n'est plus en cours. */
function currentActivity(liveRun, stepId) {
  const activity = liveRun.stepStates[stepId] == "run" && (liveRun.activities || {})[stepId];
  return activity ? [activity.thought, activity.action].filter(Boolean) : [];
}

/**
 * Applique un événement du moteur à un lancement. Renvoie le même objet si le
 * lancement n'est pas en cours ou si l'événement est inconnu.
 * Pour les deux portes, l'étape en attente est celle de l'événement, à défaut celle qui est « run ».
 */
function reduceLiveRunEvent(liveRun, event) {
  if (!liveRun || !liveRun.running) return liveRun;
  const stepId = event.step_id;
  const withStep = (state) => ({
    ...liveRun,
    stepStates: { ...liveRun.stepStates, [stepId]: state },
  });
  switch (event.type) {
    case "step_start":
      return { ...withStep("run"), activities: { ...liveRun.activities, [stepId]: null } };
    case "agent_thought":
    case "agent_call":
    case "agent_warning": {
      const activities = liveRun.activities || {};
      return { ...liveRun, activities: { ...activities, [stepId]: nextActivity(activities[stepId], event) } };
    }
    case "step_done":
      return withStep("ok");
    case "step_error":
      return withStep("err");
    case "step_skip":
      return withStep("skip");
    case "subworkflow_start":
    case "branches_start":
      return startSubSteps(liveRun, stepId, event.steps);
    case "workflow_cancelled":
      return { ...stopRunningSteps(stepId ? withStep("stop") : liveRun), gate: null };
    case "workflow_warning":
      return { ...liveRun, warnings: [...liveRun.warnings, event.message] };
    case "human_approval_required":
      return openGate(liveRun, stepId, {
        kind: "approval",
        message: event.message || "Approuver ?",
      });
    case "user_input_required":
      return openGate(liveRun, stepId, {
        kind: "input",
        prompt: event.prompt || "Saisie demandée",
        def: event.default || "",
        required: event.required !== false,
        voice: !!event.voice,
      });
    default:
      return liveRun;
  }
}

/** Lancement qui démarre (forme de `appState.liveRun`) ; `stepStates` : étapes déjà faites d'un lancement repris. */
function createLiveRun(filename, stepStates = {}) {
  return {
    filename,
    running: true,
    stopping: false,
    stepStates,
    warnings: [],
    gate: null,
    runId: null,
  };
}

/** États des étapes déjà faites d'un lancement à reprendre, pour que le suivi ne reparte pas de zéro. */
function resumedStepStates(run) {
  const states = { ok: "ok", rejected: "ok", skipped: "skip", error: "err" };
  return Object.fromEntries(
    run.steps
      .filter((step) => states[step.status])
      .map((step) => [step.id, states[step.status]]),
  );
}

/** Le moteur a enregistré le résultat : le lancement n'est plus en cours. */
function markRunSaved(liveRun, runId) {
  return liveRun ? { ...liveRun, running: false, runId } : liveRun;
}

/** L'utilisateur a répondu à la porte : elle se ferme et l'étape en attente repart. */
function closeGate(liveRun) {
  const { waitingStepId } = liveRun;
  return {
    ...liveRun,
    gate: null,
    stepStates: waitingStepId
      ? { ...liveRun.stepStates, [waitingStepId]: "run" }
      : liveRun.stepStates,
  };
}

/** Saisie validée ou annulée : la porte se ferme (l'étape reste affichée « en attente » jusqu'au prochain événement). */
function closeInputGate(liveRun) {
  return { ...liveRun, gate: null };
}

/** Arrêt demandé : la porte éventuelle disparaît, `stopping` évite le double clic. */
function markStopping(liveRun) {
  return { ...liveRun, stopping: true, gate: null };
}

/** Le backend a refusé l'arrêt. */
function clearStopping(liveRun) {
  return { ...liveRun, stopping: false };
}

/* ── Assistant CSAgent ─────────────────────────────────────────────────── */
/*
 * Forme de l'état de l'assistant :
 *   busy, messages [{role: "user"|"bot"|"err", text}], proposal
 *   {draft, diff, issues, answer, baseYaml} | null, status, gate {message} | null,
 *   renderedGate (repère de rendu), baseYaml (YAML envoyé avec la demande),
 *   overwriteArmed (confirmation d'écrasement demandée)
 */

/** État vierge de l'assistant. */
function createAssistantState() {
  return {
    busy: false,
    messages: [],
    proposal: null,
    status: "",
    gate: null,
    renderedGate: 0,
    baseYaml: "",
    overwriteArmed: false,
  };
}

/** Texte lisible d'une donnée d'événement de l'agent (chaîne, ou objet avec name/tool/text). */
function agentDataToText(data) {
  if (data == null) return "";
  if (typeof data == "string") return data;
  return String(data.name || data.tool || data.text || "");
}

const addMessage = (assistant, role, text) => [
  ...assistant.messages,
  { role, text },
];

/** L'utilisateur envoie une demande : message ajouté, assistant occupé, proposition précédente écartée. */
function startAssistantRequest(assistant, text, baseYaml) {
  return {
    ...assistant,
    messages: addMessage(assistant, "user", text),
    busy: true,
    status: "Envoi à CSAgent…",
    proposal: null,
    overwriteArmed: false,
    baseYaml,
  };
}

/** L'envoi de la demande a échoué côté backend. */
function failAssistantRequest(assistant, errorMessage) {
  return {
    ...assistant,
    busy: false,
    status: "",
    messages: addMessage(assistant, "err", errorMessage || "Envoi impossible."),
  };
}

/**
 * Applique un événement `assist_*`. Ignoré (même objet) si aucune demande n'est
 * en cours.
 *  - assist_status : texte de progression
 *  - assist_event  : événement de l'agent (accord demandé, réflexion, appel d'outil)
 *  - assist_done   : fin ; échec, « rien modifié », ou proposition à relire
 */
function reduceAssistantEvent(assistant, event) {
  if (!assistant || !assistant.busy) return assistant;
  if (event.type == "assist_status")
    return { ...assistant, status: event.text || "" };
  if (event.type == "assist_event") {
    const agentEvent = event.event || {};
    const agentEventType = agentEvent.type || "";
    if (agentEventType == "human_approval_required")
      return {
        ...assistant,
        gate: { message: agentEvent.message || "Approuver ?" },
        status: "CSAgent attend votre accord.",
      };
    if (agentEventType == "agent_thought") {
      const text = agentDataToText(agentEvent.data).replace(/\s+/g, " ").trim();
      return text ? { ...assistant, status: text.slice(0, 160) } : assistant;
    }
    if (agentEventType == "agent_call") {
      const text = agentDataToText(agentEvent.data);
      return text
        ? { ...assistant, status: `CSAgent utilise : ${text.slice(0, 80)}` }
        : assistant;
    }
    return assistant;
  }
  if (event.type == "assist_done") {
    const finished = { ...assistant, busy: false, status: "", gate: null };
    if (!event.ok)
      return {
        ...finished,
        messages: addMessage(
          assistant,
          "err",
          event.error || "L'assistant a échoué.",
        ),
      };
    if (!event.changed)
      return {
        ...finished,
        messages: addMessage(
          assistant,
          "bot",
          `CSAgent n'a rien modifié.${event.answer ? `\n${event.answer}` : ""}`,
        ),
      };
    return {
      ...finished,
      proposal: {
        draft: event.draft,
        diff: event.diff || [],
        issues: event.issues || [],
        answer: event.answer || "",
        baseYaml: assistant.baseYaml,
      },
      overwriteArmed: false,
    };
  }
  return assistant;
}

/** L'utilisateur a répondu à la demande d'accord de l'agent. */
function closeAssistantGate(assistant) {
  return { ...assistant, gate: null };
}

/** Arrêt demandé pendant que l'agent travaille. */
function markAssistantStopping(assistant) {
  return { ...assistant, status: "Arrêt en cours…" };
}

/** Proposition rejetée par l'utilisateur. */
function rejectAssistantProposal(assistant) {
  return {
    ...assistant,
    proposal: null,
    overwriteArmed: false,
    messages: addMessage(assistant, "bot", "Proposition rejetée."),
  };
}

/** Proposition appliquée dans l'éditeur (le texte lui-même est géré par la coquille). */
function markProposalApplied(assistant) {
  return {
    ...assistant,
    proposal: null,
    overwriteArmed: false,
    messages: addMessage(
      assistant,
      "bot",
      "Proposition appliquée dans l'éditeur (non enregistrée).",
    ),
  };
}

/** Premier clic sur « Appliquer » alors que le texte a changé : on demande confirmation. */
function armOverwrite(assistant) {
  return { ...assistant, overwriteArmed: true };
}

/* ── Dictée vocale ─────────────────────────────────────────────────────── */
/*
 * Forme : { state: "idle"|"recording"|"transcribing", message, errorMessage,
 *           elapsedSeconds, target: "gate"|"asst" }
 */

/** Ajoute le texte reconnu à la suite du texte existant (nouvelle ligne), sans l'écraser. */
function appendTranscript(existingText, transcript) {
  return existingText.trim()
    ? `${existingText.replace(/\s+$/, "")}\n${transcript}`
    : transcript;
}

/**
 * Applique un événement de transcription.
 * @param {{hasTarget: boolean}} context `hasTarget` : la zone de texte cible existe dans la page
 * @returns {{voice: object, transcript: string}} nouvel état, et texte à ajouter ("" si rien)
 */
function reduceVoiceEvent(voice, event, { hasTarget }) {
  if (event.type == "user_input_progress")
    return {
      voice: {
        ...voice,
        message:
          event.total > 1
            ? `Transcription… partie ${event.part}/${event.total}`
            : "Transcription en cours…",
      },
      transcript: "",
    };
  if (event.type == "user_input_transcribed") {
    const transcript = String(event.text || "").trim();
    if (transcript && hasTarget)
      return {
        voice: {
          ...voice,
          state: "idle",
          message:
            voice.target == "asst" || voice.target == "chat"
              ? "Transcription terminée : relisez, corrigez si besoin, puis envoyez."
              : "Transcription terminée : relisez et corrigez le texte avant de valider.",
        },
        transcript,
      };
    return {
      voice: {
        ...voice,
        state: "idle",
        message: "",
        errorMessage: "Aucune parole détectée.",
      },
      transcript: "",
    };
  }
  return {
    voice: {
      ...voice,
      state: "idle",
      message: "",
      errorMessage: event.message || "Transcription impossible.",
    },
    transcript: "",
  };
}

/* ── YAML et validation ────────────────────────────────────────────────── */

/**
 * Analyse UNE ligne de YAML pour la coloration (ce n'est pas un parseur : les
 * scalaires multilignes et les clés entre guillemets ne sont pas reconnus).
 * @returns {{kind: "comment", text} | {kind: "plain", text}
 *   | {kind: "entry", indent, key, value, comment, quoted}}
 */
function tokenizeYamlLine(line) {
  if (/^\s*#/.test(line)) return { kind: "comment", text: line };
  const match = line.match(/^(\s*(?:- )?)([A-Za-z_][\w-]*)(:)(.*)$/);
  if (!match) return { kind: "plain", text: line };
  let value = match[4];
  const commentIndex = value.indexOf(" #");
  const comment = commentIndex > -1 ? value.slice(commentIndex) : "";
  if (commentIndex > -1) value = value.slice(0, commentIndex);
  return {
    kind: "entry",
    indent: match[1],
    key: match[2],
    value,
    comment,
    quoted: /^\s*["'][^"']*["']\s*$/.test(value),
  };
}

/**
 * Trie les problèmes de validation par ligne et les compte.
 * @returns {{issues: object[], errorCount: number, warningCount: number}}
 */
function summarizeIssues(rawIssues) {
  const issues = [...(rawIssues || [])].sort(
    (a, b) => (a.line || 0) - (b.line || 0),
  );
  return {
    issues,
    errorCount: issues.filter((issue) => issue.level == "error").length,
    warningCount: issues.filter((issue) => issue.level != "error").length,
  };
}

/* ── Journal d'un lancement ────────────────────────────────────────────── */

/**
 * Journal reconstitué d'un lancement : les instants sont cumulés à partir des
 * durées d'étapes (ce ne sont pas des horodatages réels). Les étapes non
 * exécutées sont omises.
 * @returns {({kind: "start", offset, stepId, stepType}
 *   | {kind: "end", offset, stepId, status, duration}
 *   | {kind: "error", message})[]}
 */
function buildRunLog(steps) {
  const entries = [];
  let elapsed = 0;
  for (const step of steps) {
    if (["notrun", "skipped", "pending"].includes(step.status)) continue;
    entries.push({
      kind: "start",
      offset: elapsed,
      stepId: step.id,
      stepType: step.type,
    });
    elapsed += +step.duration || 0;
    entries.push({
      kind: "end",
      offset: elapsed,
      stepId: step.id,
      status: step.status,
      duration: step.duration,
    });
    if (step.status == "error")
      entries.push({
        kind: "error",
        message: (step.output || "").split("\n")[0],
      });
  }
  return entries;
}

/**
 * Plafonne les points d'une frise d'étapes pour qu'elle tienne toujours dans la carte :
 * les `max` premières étapes, une ellipse « +N » (`{type:"ellipsis", hidden:N}`) et la dernière étape,
 * dont la forme (fin, validation…) reste ainsi visible. Au plus `max + 2` éléments ; ne modifie pas l'entrée.
 */
function capTimelineSteps(steps, max = 11) {
  if (steps.length <= max + 1) return steps;
  return [...steps.slice(0, max), { type: "ellipsis", hidden: steps.length - max - 1 }, steps[steps.length - 1]];
}

/* ── Export pour les tests Node ────────────────────────────────────────── */
/* ── Vue graphe ────────────────────────────────────────────────────────── */
/** Répartit un texte sur `maxLines` lignes de `maxChars` caractères au plus, sans couper les mots si possible ; la dernière finit par « … » s'il en reste. */
function wrapText(text, maxChars, maxLines) {
  const lines = [""];
  for (const word of String(text).split(/\s+/).filter(Boolean)) {
    const last = lines[lines.length - 1];
    if (!last) lines[lines.length - 1] = word;
    else if (last.length + 1 + word.length <= maxChars)
      lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  const kept = lines.slice(0, maxLines);
  return kept.map((line, i) => {
    const cut = i == maxLines - 1 && lines.length > maxLines;
    return cut || line.length > maxChars
      ? `${line.slice(0, maxChars - 1).trimEnd()}…`
      : line;
  });
}

/** Nombre de passages par étape dans un chemin : Map { id → nombre }. */
function countVisits(path) {
  const visits = new Map();
  for (const id of path) visits.set(id, (visits.get(id) || 0) + 1);
  return visits;
}

/**
 * Flèches suivies par un lancement : [[de, vers], …]. `path` ne contient que les étapes démarrées ;
 * entre deux étapes sans lien direct, on passe par les étapes sautées (`skippedIds`).
 */
function findPathEdges(graph, path, skippedIds) {
  const skipped = new Set(skippedIds),
    first = graph.nodes[0] && graph.nodes[0].id,
    stops = skipped.has(first) && path[0] != first ? [first, ...path] : path,
    taken = new Map();
  for (let i = 1; i < stops.length; i++) {
    // parcours en largeur : le lien direct d'abord, puis le plus court détour par des étapes sautées
    const cameFrom = new Map(),
      queue = [stops[i - 1]];
    while (queue.length && !cameFrom.has(stops[i])) {
      const id = queue.shift();
      for (const edge of graph.edges) {
        if (edge.from != id || cameFrom.has(edge.to)) continue;
        cameFrom.set(edge.to, id);
        if (skipped.has(edge.to)) queue.push(edge.to);
      }
    }
    if (!cameFrom.has(stops[i])) continue; // le workflow a changé depuis
    let to = stops[i];
    do {
      const from = cameFrom.get(to);
      taken.set(JSON.stringify([from, to]), [from, to]);
      to = from;
    } while (to != stops[i - 1]);
  }
  return [...taken.values()];
}

/**
 * Raisons données par CSAgent aux choix d'une étape `route`, une ligne par choix (`step.routes`, un élément par
 * passage). `to` : seulement les choix qui mènent à cette étape, sans la nommer.
 */
function describeRouteReasons(step, to) {
  const routes = (step && step.routes) || [];
  return routes
    .map(({ choix, raison }, i) => ({
      choix,
      text: `${routes.length > 1 ? `Choix ${i + 1}` : "Raison du choix"}${to == null && routes.length > 1 ? ` (${choix})` : ""} : ${raison || "non précisée"}`,
    }))
    .filter(({ choix }) => to == null || choix == to)
    .map(({ text }) => text);
}

/** Une phrase par boucle du graphe, avec ses limites. */
function describeLoops(graph) {
  return graph.cycles.map((ids) => {
    const limits = graph.nodes
      .filter((node) => ids.includes(node.id) && node.max_visits != null)
      .map((node) => `max ${node.max_visits} sur ${node.id}`);
    return `Boucle : ${ids.join(", ")} (${limits.join(", ") || "aucun max_visits"}).`;
  });
}

/** Chemin en texte : « a → b → c », les répétitions sur place en « a ×3 », coupé au milieu s'il est long. */
function formatPath(path, max = 24) {
  const groups = [];
  for (const id of path) {
    const last = groups[groups.length - 1];
    if (last && last.id == id) last.count++;
    else groups.push({ id, count: 1 });
  }
  const parts = groups.map(({ id, count }) => (count > 1 ? `${id} ×${count}` : id));
  if (parts.length > max)
    parts.splice(max / 2, parts.length - max, `… (${parts.length - max} de plus) …`);
  return parts.join(" → ") || "aucune étape démarrée";
}

if (typeof module !== "undefined" && module.exports)
  module.exports = {
    wrapText,
    createLiveRun,
    resumedStepStates,
    countVisits,
    findPathEdges,
    describeRouteReasons,
    describeLoops,
    formatPath,
    capTimelineSteps,
    formatDuration,
    formatTimeAgo,
    formatDateTime,
    formatClock,
    formatOffset,
    plural,
    describeRun,
    runTone,
    filterWorkflows,
    listCategories,
    groupByCategory,
    categoryHue,
    assignCategoryHues,
    setKnownCategories,
    CATEGORY_HUES,
    CATEGORY_MIN_HUE_GAP,
    NO_CATEGORY,
    stripYamlExtension,
    suggestCopyName,
    validateFilename,
    createLiveRun,
    reduceLiveRunEvent,
    describeAgentEvent,
    currentActivity,
    listSubSteps,
    groupByBranch,
    findFailedStep,
    markRunSaved,
    closeGate,
    closeInputGate,
    markStopping,
    clearStopping,
    createAssistantState,
    agentDataToText,
    startAssistantRequest,
    failAssistantRequest,
    reduceAssistantEvent,
    closeAssistantGate,
    markAssistantStopping,
    rejectAssistantProposal,
    markProposalApplied,
    armOverwrite,
    appendTranscript,
    reduceVoiceEvent,
    tokenizeYamlLine,
    summarizeIssues,
    buildRunLog,
  };
