import time
from pymongo import MongoClient
from elasticsearch import Elasticsearch
from elasticsearch.helpers import streaming_bulk


if __package__:
    from .settings import DB_NAME, ES_URL, INDEX_NAME, MONGO_URI, source
else:
    from settings import DB_NAME, ES_URL, INDEX_NAME, MONGO_URI, source

BATCH_SIZE = 200


# Connexion aux deux bases
mongo_client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=5000
)

db = mongo_client[DB_NAME]
collection = db["listings"]

es = Elasticsearch(ES_URL, request_timeout=60)


# Transformation des documents
def generate_actions():

    for doc in collection.find().batch_size(BATCH_SIZE):

        yield {
            "_op_type": "index",
            "_index": INDEX_NAME,
            "_id": str(doc["_id"]),
            "_source": source(doc)
        }


# Synchronisation initiale
def bulk_sync():

    # Vérification de MongoDB
    mongo_client.admin.command("ping")
    print("Connexion MongoDB réussie")

    # Vérification d'Elasticsearch
    if not es.ping():
        raise ConnectionError("Elasticsearch inaccessible")

    print("Connexion Elasticsearch réussie")

    # Vérification de l'index
    if not es.indices.exists(index=INDEX_NAME):
        raise RuntimeError("Créer d'abord l'index listings")

    # Conserver le point de départ avant de lire le premier lot.
    initial_time = mongo_client.admin.command("hello")["operationTime"]
    # Nombre de documents MongoDB
    total = collection.count_documents({})

    print(f"Annonces MongoDB : {total}")



    start = time.perf_counter()

    success = 0
    failed = 0

    # Envoi par lots
    for ok, result in streaming_bulk(
        es,
        generate_actions(),
        chunk_size=BATCH_SIZE,
        max_chunk_bytes=512 * 1024,
        raise_on_error=False,
        max_retries=3
    ):

        if ok:
            success += 1
        else:
            failed += 1

            if failed <= 5:
                print("Erreur :", result["index"].get("error"))

        processed = success + failed

        if processed % 1000 == 0:
            print(f"Progression : {processed}/{total}")

    # Rendre les documents recherchables
    es.indices.refresh(index=INDEX_NAME)

    # Compter les documents Elasticsearch
    es_count = es.count(index=INDEX_NAME)["count"]

    elapsed = time.perf_counter() - start

    print("\n--- Résultat de synchronisation ---")
    print(f"Documents MongoDB : {total}")
    print(f"Documents indexés : {success}")
    print(f"Échecs : {failed}")
    print(f"Documents Elasticsearch : {es_count}")
    print(f"Durée : {elapsed:.2f} secondes")

    if failed:
        raise RuntimeError("Synchronisation à vérifier")
    if success != total or es_count != total:
        print("Écart de volumes : vérifier les écritures concurrentes ou les anciens documents.")
    db.sync_state.update_one(
        {"_id": INDEX_NAME}, {"$setOnInsert": {"start": initial_time}}, upsert=True
    )


if __name__ == "__main__":
    try:
        bulk_sync()
    finally:
        mongo_client.close()
        es.close()
