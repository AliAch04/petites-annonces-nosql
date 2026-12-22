import time
from pymongo import MongoClient
from elasticsearch import Elasticsearch
from elasticsearch.helpers import streaming_bulk


# Configuration
MONGO_URI = "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true"
ES_URL = "http://localhost:9200"

DB_NAME = "petites_annonces"
INDEX_NAME = "listings"
BATCH_SIZE = 1000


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

        # Récupérer et retirer l'identifiant MongoDB
        doc_id = str(doc.pop("_id"))

        # Convertir l'identifiant du vendeur
        if "seller_id" in doc:
            doc["seller_id"] = str(doc["seller_id"])

        # Transformer les coordonnées géographiques
        if "location" in doc:
            lon, lat = doc["location"]["coordinates"]

            doc["location"] = {
                "lon": lon,
                "lat": lat
            }

        # Préparer l'action Elasticsearch
        yield {
            "_op_type": "index",
            "_index": INDEX_NAME,
            "_id": doc_id,
            "_source": doc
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

    # Nombre de documents MongoDB
    total = collection.count_documents({})

    print(f"Annonces MongoDB : {total}")

    if total == 0:
        print("Aucune annonce à synchroniser")
        return

    start = time.perf_counter()

    success = 0
    failed = 0

    # Envoi par lots
    for ok, result in streaming_bulk(
        es,
        generate_actions(),
        chunk_size=BATCH_SIZE,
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

        if processed % BATCH_SIZE == 0:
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

    if failed or success != total or es_count != total:
        raise RuntimeError("Synchronisation à vérifier")


if __name__ == "__main__":
    try:
        bulk_sync()
    finally:
        mongo_client.close()
        es.close()