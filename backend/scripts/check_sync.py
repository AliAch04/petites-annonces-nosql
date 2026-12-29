"""Contrôle local. Crée une seule annonce et la supprime par son identifiant."""
import time
import uuid
import requests

BASE = "http://127.0.0.1:8000/api"


def call(method, path, **kwargs):
    response = requests.request(method, BASE + path, timeout=12, **kwargs)
    response.raise_for_status()
    return response.json()


def wait_for(key, term, expected):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        hits = call("GET", "/search/es", params={"q": term, "category": "voitures"})["results"]
        row = next((hit for hit in hits if hit["_id"] == key), None)
        if (row is None and expected is None) or (row and row["price"] == expected):
            return
        time.sleep(0.5)
    raise TimeoutError(f"État attendu introuvable pour {key}. Vérifier le processus Change Streams.")


def main():
    term = uuid.uuid4().hex
    payload = dict(title="Test " + term, description=term, city="Fès", price=120000,
                   category="voitures", lat=34.0331, lon=-5.0003, attributes={"brand": "Test"})
    key = call("POST", "/listings", json=payload)["id"]
    print("ID temporaire", key)
    path = "/listings/" + key
    try:
        wait_for(key, term, 120000)
        print("Insertion OK")
        call("PUT", path, json={"price": 118000})
        wait_for(key, term, 118000)
        print("Modification OK")
    finally:
        call("DELETE", path)
    wait_for(key, term, None)
    print("Suppression OK")


if __name__ == "__main__":
    main()
