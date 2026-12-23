"""
nodes/agent_node.py — CSAgent node
────────────────────────────────────
Sends a natural-language prompt to a running CSAgent --api instance and
streams the SSE events back, printing thoughts, tool calls, and results
in real time.

CSAgent must be started separately (from the workflow/ directory):
    csagent --api --yes --port 8080 --api-key demo-secret

Confirmations
─────────────
Without --yes, CSAgent sends a `confirm` event before every destructive tool
(write_file, edit_file, ...) and WAITS for `POST /api/confirm` (body true/false).
This node answers it:
  • default            → asks the human (UI approval bar, or terminal y/n)
  • auto_confirm: true → approves automatically (same as starting CSAgent with --yes)

Default connection settings can be overridden per-step:
    csagent_url:  http://localhost:9090
    csagent_key:  my-other-key
    auto_confirm: true

Sortie structurée
─────────────────
Avec `output_schema`, la réponse doit être un objet JSON conforme (voir sortie_structuree.py) ; il est rangé
dans `data` : {{id.data.champ}}, ou {"var": "id.data.champ"} dans next_if. Une réponse non conforme est
redemandée une fois, avec les erreurs ; un second échec met l'étape en erreur.
"""

import http.client
import json
import os
import queue
import secrets
import socket
import threading
import time
from urllib.request import urlopen, Request
from urllib.error   import URLError, HTTPError
import console
import sortie_structuree
from console import ecrire as print      # dans une branche parallel, chaque ligne dit de quelle branche elle vient
from . import register

# ── defaults (match start_agent scripts) ──────────────────────────────────────
# Adresse et clé de CSAgent : variables d'environnement CSAGENT_URL / CSAGENT_KEY, sinon localhost:8080 / demo-secret.
# (start_agent et start_csagent les renseignent d'après leurs réglages PORT et API_KEY.)
DEFAULT_URL = os.environ.get("CSAGENT_URL", "").strip().rstrip("/") or "http://localhost:8080"
DEFAULT_KEY = os.environ.get("CSAGENT_KEY", "").strip() or "demo-secret"

# Réglage courant : FlowPortal le change quand il démarre lui-même CSAgent (port libre, clé générée).
_settings = {"url": DEFAULT_URL, "key": DEFAULT_KEY}
# Rappel posé par csagent_worker : attend que le worker démarre (rend (prêt, raison)). None = rien à attendre.
READY_WAIT = None


def configure(url: str, key: str) -> None:
    _settings["url"], _settings["key"] = url.rstrip("/"), key


def current_url() -> str:
    return _settings["url"]


def current_key() -> str:
    return _settings["key"]

MAX_RELANCES = 1           # output_schema : nouvelles demandes après une réponse non conforme (borne le coût)
IDLE_NOTICE_EVERY = 15     # seconds of silence before a "still waiting" notice

# ── ANSI colours (re-declared locally so this module is self-contained) ───────
_RST = "\033[0m"; _DIM = "\033[2m"; _CYN = "\033[96m"
_BLU = "\033[94m"; _GRN = "\033[92m"; _RED = "\033[91m"; _YLW = "\033[93m"


def _drop_connection(resp) -> None:
    """Coupe la connexion d'une réponse HTTP en cours de lecture, depuis un autre thread : la lecture bloquée se réveille
    (fin de flux) au lieu d'attendre la prochaine ligne. Le bloc `with` du lecteur ferme ensuite la réponse proprement."""
    if resp is None:
        return
    try:
        resp.fp.raw._sock.shutdown(socket.SHUT_RDWR)      # réveille un recv() bloqué, sous Windows comme sous Linux
    except Exception:
        try:
            resp.close()                                    # repli si l'accès à la prise n'est pas possible
        except Exception:
            pass


def _lever_delai(resp) -> None:
    """Retire le délai de lecture de la prise : passé la connexion, c'est _Stream qui mesure le silence."""
    try:
        resp.fp.raw._sock.settimeout(None)
    except AttributeError:
        pass                                                # la prise garde son délai : une réponse humaine tardive échouera


class _Stream:
    """Flux SSE lu dans un thread à part : le thread appelant n'est jamais bloqué sur le réseau.

    Il peut donc réagir à l'arrêt (`cancel`) en moins d'une seconde, quelle que soit la plate-forme
    (couper un socket depuis un autre thread ne débloque pas toujours la lecture, notamment sous Windows).
    Les erreurs réseau (délai dépassé, connexion refusée…) sont relancées dans le thread appelant.

    Une fois la connexion établie, le silence se mesure côté appelant, et seulement pendant qu'il attend une ligne :
    le temps que met une personne à répondre à une demande d'accord ne compte pas.
    """

    POLL = 0.2

    def __init__(self, req, timeout, cancel):
        self._req, self._timeout, self._cancel = req, timeout, cancel
        self._q: queue.Queue = queue.Queue()
        self._resp = None
        self._abandoned = threading.Event()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            resp = urlopen(self._req, timeout=self._timeout)
            self._resp = resp
            _lever_delai(resp)
            try:
                if self._abandoned.is_set():
                    return
                for raw in resp:
                    self._q.put(("line", raw))
                    if self._abandoned.is_set():
                        return
                self._q.put(("end", None))
            finally:
                try:
                    resp.close()
                except Exception:
                    pass
        except BaseException as exc:                 # relancée côté appelant
            self._q.put(("exc", exc))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._abandoned.set()
        _drop_connection(self._resp)                 # au mieux : libère le thread de lecture s'il est bloqué
        return False

    def __iter__(self):
        attente = time.monotonic()
        while True:
            try:
                kind, value = self._q.get(timeout=self.POLL)
            except queue.Empty:
                if self._cancel is not None and self._cancel.is_set():
                    return                           # arrêt demandé : l'appelant le constate et s'en va
                if time.monotonic() - attente >= self._timeout:
                    raise TimeoutError(f"aucune donnée depuis {self._timeout}s")
                continue
            if kind == "line":
                yield value
                attente = time.monotonic()           # l'appelant a pu attendre une personne
            elif kind == "end":
                return
            else:
                raise value


def _truthy(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "y", "on")


def _fmt_args(a, limit: int = 90) -> str:
    """CSAgent sends call arguments as a JSON *string*: show it compactly."""
    text = a if isinstance(a, str) else json.dumps(a or {}, ensure_ascii=False)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "…"


def _describe_call(tool: str, last_call: dict | None) -> str:
    """Short human label for the tool awaiting confirmation (e.g. its path)."""
    detail = ""
    if last_call and last_call.get("n") == tool:
        a = last_call.get("a")
        try:
            args = json.loads(a) if isinstance(a, str) else (a or {})
        except Exception:
            args = {}
        if isinstance(args, dict):
            for k in ("path", "file", "cmd", "command", "name"):
                if args.get(k):
                    detail = " ".join(str(args[k]).split())[:80]
                    break
    return f" sur {detail}" if detail else ""


def _requete(url: str, key: str, prompt: str) -> Request:
    """POST /api/chat, l'instruction dans un formulaire : dans l'adresse, CSAgent la refuse (HTTP 414) au-delà de
    8 000 caractères encodés environ, et un accent en compte 6."""
    frontiere = f"FlowPortal-{secrets.token_hex(16)}"
    corps = (f'--{frontiere}\r\nContent-Disposition: form-data; name="prompt"\r\n\r\n'
             f"{prompt}\r\n--{frontiere}--\r\n").encode("utf-8")
    return Request(f"{url}/api/chat", data=corps, method="POST",
                   headers={"Authorization": f"Bearer {key}",
                            "Content-Type": f"multipart/form-data; boundary={frontiere}"})


def _refus(exc: HTTPError) -> str:
    """Message pour une réponse HTTP d'erreur : la clé d'API pour 401 et 403, sinon la raison que donne CSAgent."""
    msg = f"CSAgent a répondu HTTP {exc.code} ({exc.reason})"
    if exc.code in (401, 403):
        return f"{msg} — clé d'API ?"
    try:
        raison = exc.read(300).decode("utf-8", "replace").strip()
    except Exception:                                          # noqa: BLE001
        raison = ""
    return f"{msg} : {raison}" if raison else msg


def _post_confirm(url: str, key: str, approved: bool):
    """Answer a pending `confirm` event. Returns (ok, error_message)."""
    req = Request(
        f"{url}/api/confirm",
        data=b"true" if approved else b"false",
        method="POST",
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=15) as resp:
            resp.read()
        return True, ""
    except Exception as exc:                                   # noqa: BLE001
        return False, str(exc)


@register("agent", summary="Envoie une instruction à CSAgent et suit son raisonnement en direct ; sortie : sa dernière réponse.", params={
    "prompt":       ("instruction en langage naturel envoyée à CSAgent", True),
    "csagent_url":  ("URL de CSAgent (défaut : le moteur lancé par FlowPortal, sinon CSAGENT_URL, sinon http://localhost:8080)", False),
    "csagent_key":  ("clé d'API (défaut demo-secret)", False),
    "timeout":      ("secondes sans donnée avant abandon (défaut 180)", False),
    "auto_confirm": ("true = approuver automatiquement les demandes de confirmation de CSAgent", False),
    "output_schema": ("schéma (sous-ensemble de JSON Schema : type, required, properties, enum, minimum, maximum, items) "
                      "de l'objet JSON que CSAgent doit renvoyer ; l'objet vérifié se lit avec {{id.data.champ}}", False),
})
def agent(params: dict) -> dict:
    """
    Send a prompt to CSAgent and stream its response.

    Params:
        prompt       (str):  natural-language instruction for the agent
        csagent_url  (str):  override the default CSAgent URL
        csagent_key  (str):  override the default API key
        timeout      (int):  max seconds without data from CSAgent (default 180)
        auto_confirm (bool): approve CSAgent's `confirm` requests automatically
                             (default false → ask the human). Also enabled by the
                             environment variable CSFLOW_AUTO_CONFIRM=1.
        output_schema (dict): la réponse doit être un objet JSON conforme à ce schéma

    Output fields:
        output:   last thought the agent produced (its final answer)
        thoughts: all thoughts joined with newlines
        data:     l'objet JSON vérifié (avec output_schema seulement)
    """
    prompt = params.get("prompt", "").strip()
    schema = params.get("output_schema")
    if schema is None:
        return _echange(params, prompt)

    result, erreurs = demander_json(params, prompt, {"type": "object", **schema})
    if erreurs:
        return {"output": _non_conforme(erreurs, result["output"]), "thoughts": result["thoughts"], "status": "error"}
    return result


def demander_json(params: dict, prompt: str, schema: dict, attendu: str = "à output_schema") -> tuple:
    """Pose une question à CSAgent et vérifie que sa réponse contient un objet JSON conforme à `schema`, avec
    MAX_RELANCES relance(s). `attendu` complète l'avertissement affiché à la relance (« réponse non conforme … »).

    Rend (résultat, erreurs) :
      - réponse conforme : résultat de l'échange avec l'objet dans `data`, [] ;
      - réponse non conforme malgré la relance : dernier résultat, sans `data`, et la liste des erreurs ;
      - CSAgent injoignable, arrêt demandé… : résultat en `status: error`, []."""
    cancel, emit = params.get("_cancel"), params.get("_callback")
    thoughts, erreurs = [], []
    for essai in range(1 + MAX_RELANCES):
        if essai:
            if cancel is not None and cancel.is_set():
                return {"output": "Arrêté par l'utilisateur", "status": "error"}, []
            msg = f"réponse non conforme {attendu}, CSAgent est relancé : " + " ; ".join(erreurs)
            if emit:
                emit({"type": "agent_warning", "data": msg})
            else:
                print(f"  {_YLW}⚠  {msg}{_RST}")
        result = _echange(params, sortie_structuree.consigne(prompt, schema, erreurs))
        if result["status"] != "ok":                 # CSAgent injoignable, arrêt demandé… : rien à vérifier
            return result, []
        thoughts.append(result["thoughts"])
        result["thoughts"] = "\n".join(thoughts)
        data, erreurs = _lire_reponse(result["output"], schema)
        if not erreurs:
            return {**result, "data": data}, []
    return result, erreurs


def _lire_reponse(texte: str, schema: dict):
    """(objet JSON, []) si la réponse est conforme, sinon (None, erreurs)."""
    data = sortie_structuree.extraire_json(texte)
    if data is None:
        return None, ["aucun objet JSON lisible dans la réponse"]
    erreurs = sortie_structuree.valider(data, schema)
    return (None, erreurs) if erreurs else (data, [])


def _non_conforme(erreurs: list, texte: str) -> str:
    extrait = texte if len(texte) <= 500 else texte[:499] + "…"
    return (f"La réponse de CSAgent ne respecte pas output_schema, même après {MAX_RELANCES} relance :\n"
            + "\n".join(f"- {e}" for e in erreurs) + f"\nRéponse reçue : {extrait}")


def _echange(params: dict, prompt: str) -> dict:
    """Un aller-retour avec CSAgent : envoie `prompt`, suit le flux et rend {output, thoughts, status}."""
    url      = str(params.get("csagent_url") or current_url())
    key      = str(params.get("csagent_key") or current_key())
    timeout  = int(params.get("timeout", 180))
    auto     = _truthy(params.get("auto_confirm", os.environ.get("CSFLOW_AUTO_CONFIRM", "0")))
    # Injected by the engine when a UI is attached.
    emit     = params.get("_callback")        # callback({"type": "agent_*", ...})
    cancel   = params.get("_cancel")           # threading.Event : arrêt demandé depuis le portail
    wait_fn  = params.get("_wait_approval")   # blocks until the UI answers

    if READY_WAIT is not None and not params.get("csagent_url"):
        ready, why = READY_WAIT(cancel)
        if not ready:
            return {"output": why or "CSAgent n'est pas disponible.", "status": "error"}

    req = _requete(url, key, prompt)

    thoughts: list[str] = []
    last_call: dict | None = None

    def _print_or_emit(event: dict):
        """Forward to UI callback if present, otherwise print to terminal."""
        if emit:
            emit(event)
            return
        etype = event.get("type", "")
        data  = event.get("data", "")
        if etype == "agent_thought":
            text = str(data)
            if len(text) > 220:
                text = text[:217] + "…"
            for tline in text.splitlines():
                if tline.strip():
                    print(f"  {_CYN}💭 {tline}{_RST}")
        elif etype == "agent_call":
            tool = data.get("n", "?")
            print(f"  {_BLU}🔧 {tool}{_RST}  {_DIM}{_fmt_args(data.get('a', {}))}{_RST}")
        elif etype == "agent_result":
            ok      = data.get("ok", True)
            snippet = str(data.get("output", ""))[:110].replace("\n", " ")
            col = _GRN if ok else _RED
            print(f"  {col}{'✓' if ok else '✗'}  {snippet}{_RST}")
        elif etype == "agent_model":
            print(f"  {_DIM}[model: {data}]{_RST}")
        elif etype == "agent_warning":
            print(f"  {_YLW}⚠  {data}{_RST}")

    # ── silence watcher: tells the user CSAgent is still being waited on ──────
    last_event = [time.time()]
    awaiting   = [False]            # True while waiting for a human answer
    stop_idle  = threading.Event()

    branche = getattr(console.fil, "branche", None)

    def _idle_watch():
        console.fil.branche = branche             # ce fil écrit au nom de la même branche
        while not stop_idle.wait(IDLE_NOTICE_EVERY):
            silent = int(time.time() - last_event[0])
            if not awaiting[0] and silent >= IDLE_NOTICE_EVERY:
                _print_or_emit({"type": "agent_warning",
                                "data": f"⏳ en attente de CSAgent depuis {silent}s…"})

    def _ask_confirm(tool: str) -> bool:
        """Answer a `confirm` event: auto, or ask the human."""
        what = f"« {tool} »{_describe_call(tool, last_call)}"
        if auto:
            _print_or_emit({"type": "agent_warning",
                            "data": f"✓ confirmation auto-approuvée : {what}"})
            return True

        msg = f"CSAgent demande l'autorisation d'exécuter {what} — approuver ?"
        if emit:
            emit({"type": "human_approval_required", "message": msg})
        else:
            print(f"\n  {_YLW}❓  {msg}{_RST}")

        if wait_fn:
            answer = wait_fn()                       # blocks until the UI resolves
        else:
            try:
                answer = "approved" if input("  Approve? [y/n]: ").strip().lower() == "y" \
                         else "rejected"
            except EOFError:
                answer = "rejected"
        if not emit:
            col = _GRN if answer == "approved" else _RED
            print(f"  {col}{'✓' if answer == 'approved' else '✗'}  {answer.capitalize()}{_RST}")
        return answer == "approved"

    threading.Thread(target=_idle_watch, daemon=True).start()

    stopped = {"output": "Arrêté par l'utilisateur", "status": "error"}
    try:
        with _Stream(req, timeout, cancel) as resp:
            if cancel is not None and cancel.is_set():           # arrêt demandé pendant la connexion
                return stopped
            for raw_line in resp:
                if cancel is not None and cancel.is_set():
                    return stopped
                line = raw_line.decode("utf-8").rstrip("\r\n")
                if not line.startswith("data:"):
                    continue
                try:
                    ev = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue

                last_event[0] = time.time()
                etype = ev.get("type", "")
                data  = ev.get("data", "")

                if etype == "thought":
                    thoughts.append(str(data))
                    _print_or_emit({"type": "agent_thought", "data": str(data)})

                elif etype == "call":
                    last_call = data if isinstance(data, dict) else None
                    _print_or_emit({"type": "agent_call", "data": data})

                elif etype == "result":
                    ok      = not data.get("e", False)
                    out_str = str(data.get("r", ""))
                    _print_or_emit({"type": "agent_result",
                                    "data": {"ok": ok, "output": out_str}})

                elif etype == "model":
                    _print_or_emit({"type": "agent_model", "data": data})

                elif etype in ("warning", "danger"):
                    _print_or_emit({"type": "agent_warning", "data": data})

                elif etype == "confirm":
                    tool = data.get("tool", "?") if isinstance(data, dict) else str(data)
                    awaiting[0] = True
                    try:
                        approved = _ask_confirm(tool)
                    finally:
                        awaiting[0] = False
                        last_event[0] = time.time()
                    ok, err = _post_confirm(url, key, approved)
                    if not ok:
                        return {"output": f"POST /api/confirm a échoué : {err}",
                                "status": "error"}

                elif etype == "step":
                    pass            # {"n": 1, "m": 30} — progression interne, sans intérêt ici

                elif etype == "done":
                    final = thoughts[-1] if thoughts else "done"
                    return {
                        "output":   final,
                        "thoughts": "\n".join(thoughts),
                        "status":   "ok",
                    }

                elif etype == "error":
                    return {"output": str(data), "status": "error"}

                else:               # événement inconnu : on l'affiche plutôt que de l'ignorer
                    _print_or_emit({"type": "agent_warning",
                                    "data": f"événement CSAgent « {etype} » : {str(data)[:120]}"})

        if cancel is not None and cancel.is_set():               # flux coupé par l'arrêt, pas par CSAgent
            return stopped
        # CSAgent finit toujours par « done » ou « error » : sans eux, la réponse est incomplète (processus tué, plantage)
        return {"output": "CSAgent a coupé la connexion avant la fin de sa réponse.", "thoughts": "\n".join(thoughts),
                "status": "error"}

    except (TimeoutError, socket.timeout):
        if cancel is not None and cancel.is_set():
            return stopped
        msg = (f"Aucune donnée de CSAgent depuis {timeout}s — abandon.\n"
               f"  → CSAgent attend peut-être une confirmation, ou le modèle ne répond plus.")
        _print_or_emit({"type": "agent_warning", "data": msg})
        return {"output": msg, "status": "error"}

    except HTTPError as exc:
        msg = _refus(exc)
        _print_or_emit({"type": "agent_warning", "data": msg})
        return {"output": msg, "status": "error"}

    except URLError as exc:
        msg = (
            f"Cannot reach CSAgent at {url}\n"
            f"  → {exc}\n"
            f"  → Is CSAgent running?  See start_agent.bat / start_agent.sh"
        )
        print(f"\n  {_RED}{msg}{_RST}\n")
        return {"output": str(exc), "status": "error"}

    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        if cancel is not None and cancel.is_set():               # lecture interrompue par notre propre coupure
            return stopped
        raise

    finally:
        stop_idle.set()
