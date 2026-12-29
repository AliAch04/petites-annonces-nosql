"""Un seul consommateur par index. Le checkpoint reste dans le volume MongoDB."""
import time
from elasticsearch import Elasticsearch, ApiError
from elastic_transport import TransportError
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
if __package__:
    from .settings import DB_NAME, ES_URL, INDEX_NAME, MONGO_URI, source
else:
    from settings import DB_NAME, ES_URL, INDEX_NAME, MONGO_URI, source


def apply_event(es, event):
    op = event["operationType"]
    if op not in ("insert", "update", "replace", "delete"):
        raise RuntimeError(f"Collection modifiée ({op}). Vérifier la source et reconstruire l'index.")
    key = str(event["documentKey"]["_id"])
    doc = event.get("fullDocument")
    if op == "delete" or (op == "update" and doc is None):
        # updateLookup peut être vide si une suppression a déjà eu lieu.
        result = es.options(ignore_status=404).delete(index=INDEX_NAME, id=key)
        if result.get("result") not in ("deleted", "not_found"):
            raise RuntimeError("Index indisponible pendant la suppression")
    else:
        es.index(index=INDEX_NAME, id=key, document=source(doc))


def consume(db, es):
    if not es.indices.exists(index=INDEX_NAME):
        raise RuntimeError("Créer l'index et lancer le Bulk avant l'écoute.")
    state = db.sync_state
    key = {"_id": INDEX_NAME}
    saved = state.find_one(key)
    if not saved:
        raise RuntimeError("Lancer bulk_sync.py une première fois pour initialiser la reprise.")
    resume = ({"resume_after": saved["token"]} if "token" in saved
              else {"start_at_operation_time": saved["start"]})
    with db.listings.watch(full_document="updateLookup", **resume) as stream:
        print("Écoute de listings active", flush=True)
        last = saved.get("token")
        checkpoint_time = time.monotonic()
        while stream.alive:
            event = stream.try_next()
            if event:
                apply_event(es, event)
                print(event["operationType"], event["documentKey"]["_id"], flush=True)
            token = stream.resume_token
            if token and token != last and (event or time.monotonic() - checkpoint_time > 30):
                state.replace_one(key, {**key, "token": token}, upsert=True)
                last, checkpoint_time = token, time.monotonic()
    raise RuntimeError("Flux invalidé. Vérifier la collection MongoDB.")


def main():
    with MongoClient(MONGO_URI) as mongo, Elasticsearch(ES_URL) as es:
        while True:
            try:
                consume(mongo[DB_NAME], es)
            except (ConnectionFailure, TransportError, ApiError) as exc:
                if isinstance(exc, ApiError) and exc.status_code not in (429, 502, 503, 504):
                    raise
                print("Connexion interrompue, reprise dans 5 s", exc, flush=True)
                time.sleep(5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Écoute arrêtée")
