"""Publicador independiente de enlaces de Otro Chaco en Facebook."""
import argparse
import html
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
import requests

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "facebook-state.json"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
BASE = "https://otrochaco.com.ar"
PAGE = "1503777159477178"
GRAPH = "https://graph.facebook.com/v27.0/"
def now():
    return datetime.now(timezone.utc)
def stamp():
    return now().isoformat()
def date(value):
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return datetime.min.replace(tzinfo=timezone.utc)
def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", str(value or ""))).split())
def key(a):
    return str(a.get("id") or a["slug"])
def url(a):
    return BASE + "/noticias/" + quote(a["slug"], safe="") + "/"
def message(a):
    title = plain(a["title"])
    summary = plain(a.get("summary") or a.get("excerpt") or a.get("subtitle") or a.get("description") or a.get("bajada"))
    return "\n\n".join(x for x in (title, summary[:1000]) if x)
def api(method, edge, **params):
    try:
        r = requests.request(method, GRAPH + edge,
            headers={"Authorization": "Bearer " + os.environ["FB_PAGE_TOKEN"]},
            timeout=(10, 40), **({"params": params} if method == "GET" else {"data": params}))
    except requests.RequestException:
        raise RuntimeError("Error de conexión con Meta; resultado no confirmado.") from None
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError("Respuesta no JSON de Meta (HTTP %s)." % r.status_code) from None
    if not r.ok or "error" in data:
        e = data.get("error", {})
        raise RuntimeError("Meta rechazó la solicitud: HTTP %s, código %s, subcódigo %s." % (r.status_code, e.get("code"), e.get("error_subcode")))
    return data
def verify():
    if not os.getenv("FB_PAGE_TOKEN", "").strip():
        raise RuntimeError("Falta el secreto FB_PAGE_TOKEN.")
    # El destino es fijo y se comprueba contra la identidad real del token en Meta.
    data = api("GET", "me", fields="id,name")
    if str(data.get("id")) != PAGE:
        raise RuntimeError("El token no corresponde a la página de Facebook de Otro Chaco.")
    print("Página verificada:", data.get("name"), PAGE)
def articles():
    r = requests.get(BASE + "/data/list.json", params={"fb_sync": int(now().timestamp())}, timeout=(10, 30))
    r.raise_for_status()
    arr = r.json()["articles"]
    return [a for a in arr if a.get("slug") and plain(a.get("title"))
            and a.get("status", "published") == "published"
            and a["slug"] not in CFG.get("excluded_slugs", [])
            and (not a.get("expiresAt") or a.get("permanent") is True or date(a["expiresAt"]) > now())]
def git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True)
def save(state):
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    git("add", STATE.name)
    git("commit", "-m", "OC: registro de Facebook [skip ci]")
    git("push", "origin", "HEAD:" + os.environ.get("FB_BRANCH", "main"))
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["verify", "preview", "test", "publish", "initial"])
    mode = parser.parse_args().mode
    verify()
    if mode == "verify":
        print("Identidad de la página confirmada. No se publicó nada.")
        return
    arr = articles()
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"start_at": None, "posts": {}}
    if mode == "preview":
        if arr:
            a = max(arr, key=lambda x: date(x.get("publishedAt")))
            print(message(a), url(a), sep="\n\n")
        else:
            print("No hay noticias disponibles.")
        return
    if mode == "publish" and os.getenv("FB_ENABLED") != "true":
        raise RuntimeError("Activar FB_ENABLED=true antes de la publicación automática.")
    if not state["start_at"]:
        state["start_at"] = stamp()
        save(state)
        if mode == "publish":
            print("Inicio registrado. Solo se publicarán noticias nuevas desde ahora.")
            return
    cutoff = now() - timedelta(hours=24)
    start = cutoff if mode == "test" else max(cutoff, date(state["start_at"]))
    recent = sum(date(p.get("attempt_at")) >= cutoff for p in state["posts"].values())
    limit = min(1 if mode == "test" else 2, max(0, 24 - recent))
    pending = [a for a in arr if key(a) not in state["posts"] and date(a.get("publishedAt")) >= start]
    pending.sort(key=lambda a: date(a.get("publishedAt")), reverse=mode == "test")
    if mode == "initial":
        if "initial_batch" not in state:
            candidates = sorted(arr, key=lambda a: date(a.get("publishedAt")), reverse=True)
            keys = dict.fromkeys(key(a) for a in candidates if key(a) not in state["posts"])
            state["initial_batch"] = list(keys)[:15]
            save(state)
        by_key = {key(a): a for a in arr}
        pending = [by_key[k] for k in reversed(state["initial_batch"])
                   if k in by_key and k not in state["posts"]]
        limit = max(0, 24 - recent)
    for a in pending[:limit]:
        k = key(a)
        record = {"status": "attempted", "attempt_at": stamp(), "url": url(a)}
        state["posts"][k] = record
        save(state)
        try:
            result = api("POST", PAGE + "/feed", message=message(a), link=url(a), published="true")
            if not result.get("id"):
                raise RuntimeError("Meta no devolvió ID de publicación.")
        except RuntimeError:
            record["status"] = "unconfirmed"
            save(state)
            raise
        record.update(status="published", post_id=result["id"], published_at=stamp())
        save(state)
        print("Publicación confirmada:", result["id"], url(a))
    if not pending or not limit:
        print("Sin noticias nuevas elegibles o cupo diario agotado.")
if __name__ == "__main__":
    main()
