import json
from pathlib import Path
from elasticsearch import Elasticsearch

if __package__:
    from .settings import ES_URL, INDEX_NAME
else:
    from settings import ES_URL, INDEX_NAME

es = Elasticsearch(ES_URL)

# Chemin vers le fichier de configuration
MAPPING_PATH = (
    Path(__file__).resolve().parent.parent
    / "config"
    / "es_mapping.json"
)


def create_index():

    # Vérifier la connexion
    if not es.ping():
        raise ConnectionError("Elasticsearch est inaccessible")

    print("Connexion à Elasticsearch réussie")

    # Vérifier si l'index existe déjà
    if es.indices.exists(index=INDEX_NAME):
        print(f"L'index {INDEX_NAME} existe déjà")
        return

    # Charger le fichier JSON
    with open(MAPPING_PATH, "r", encoding="utf-8") as file:
        config = json.load(file)

    # Créer l'index
    response = es.indices.create(
        index=INDEX_NAME,
        settings=config["settings"],
        mappings=config["mappings"]
    )

    if response["acknowledged"]:
        print(f"Index {INDEX_NAME} créé avec succès")
    else:
        print("Création non confirmée, vérifier l'index")


if __name__ == "__main__":
    create_index()
