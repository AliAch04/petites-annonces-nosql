import random
import time
from datetime import datetime, timedelta, timezone
from faker import Faker
from pymongo import MongoClient, GEOSPHERE, TEXT, ASCENDING

fake = Faker("fr_FR")

# Connexion au Replica Set lancé via Docker Compose
MONGO_URI = "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true"
DB_NAME = "petites_annonces"

# Villes avec coordonnées réelles [longitude, latitude]
CITIES = [
    {"name": "Rabat", "coords": [-6.8498, 34.0209]},
    {"name": "Casablanca", "coords": [-7.5898, 33.5731]},
    {"name": "Marrakech", "coords": [-7.9811, 31.6295]},
    {"name": "Tanger", "coords": [-5.8340, 35.7595]},
    {"name": "Fès", "coords": [-5.0003, 34.0331]},
    {"name": "Agadir", "coords": [-9.5981, 30.4278]},
    {"name": "Meknès", "coords": [-5.5407, 33.8935]},
    {"name": "Oujda", "coords": [-1.9086, 34.6814]},
]

# Données réalistes par catégorie (Modèle polymorphe)
CAR_MODELS = [
    ("Peugeot", ["208", "308", "2008", "3008"]),
    ("Renault", ["Clio 5", "Megane", "Captur", "Duster"]),
    ("Dacia", ["Sandero", "Logan", "Duster", "Jogger"]),
    ("Volkswagen", ["Golf 8", "Polo", "Tiguan", "Passat"]),
    ("Hyundai", ["i20", "i30", "Tucson", "Accent"]),
]
FUELS = ["Essence", "Diesel", "Hybride", "Électrique"]
TRANSMISSIONS = ["Manuelle", "Automatique"]

PHONE_MODELS = [
    ("Apple", ["iPhone 13", "iPhone 14 Pro", "iPhone 15", "iPhone 15 Pro Max"]),
    ("Samsung", ["Galaxy S23", "Galaxy S24 Ultra", "Galaxy A54", "Galaxy Z Flip 5"]),
    ("Xiaomi", ["Redmi Note 13", "Xiaomi 14", "Poco X6 Pro"]),
    ("Oppo", ["Reno 11", "Find X6", "A79"]),
]
CONDITIONS = ["Neuf", "Très bon état", "Bon état", "État correct"]

JOB_TITLES = [
    "Développeur Full Stack", "Ingénieur Data", "Chef de Projet Digital",
    "Comptable Confirmé", "Commercial B2B", "Designer UI/UX",
    "Technicien Réseau", "Responsable Marketing", "Analyste Cybersécurité",
]
CONTRACTS = ["CDI", "CDD", "Freelance", "Stage"]
SECTORS = ["Informatique", "Finance", "Marketing", "Commerce", "Industrie"]

FURNITURE_ITEMS = [
    ("Canapé", ["Velours", "Tissu", "Cuir"]),
    ("Table à manger", ["Bois massif", "Chêne", "Verre"]),
    ("Bureau", ["Bois", "Métal", "Mélaminé"]),
    ("Armoire", ["Bois", "Pin", "MDF"]),
    ("Lit double", ["Bois massif", "Tissu", "Métal"]),
]


def jitter_coords(coords):
    """Ajoute un léger décalage (~5 km max) autour du centre-ville."""
    lon, lat = coords
    return [
        round(lon + random.uniform(-0.05, 0.05), 6),
        round(lat + random.uniform(-0.05, 0.05), 6),
    ]


def generate_listing(user_ids):
    category = random.choice(["voitures", "telephones", "emploi", "meubles"])
    city = random.choice(CITIES)
    created_at = datetime.now(timezone.utc) - timedelta(days=random.randint(0, 180))

    if category == "voitures":
        brand, models = random.choice(CAR_MODELS)
        model = random.choice(models)
        year = random.randint(2014, 2025)
        mileage = random.randint(5000, 220000)
        fuel = random.choice(FUELS)
        transmission = random.choice(TRANSMISSIONS)
        price = random.randint(60000, 380000)
        title = f"{brand} {model} {year} {fuel}"
        description = (
            f"À vendre {brand} {model} de {year}, {mileage} km, carburant {fuel.lower()}, "
            f"boîte {transmission.lower()}. Entretien régulier, disponible à {city['name']}."
        )
        attributes = {
            "brand": brand,
            "model": model,
            "year": year,
            "mileage": mileage,
            "fuel": fuel,
            "transmission": transmission,
        }

    elif category == "telephones":
        brand, models = random.choice(PHONE_MODELS)
        model = random.choice(models)
        storage = random.choice([64, 128, 256, 512])
        condition = random.choice(CONDITIONS)
        price = random.randint(1500, 15000)
        title = f"{brand} {model} {storage}Go - {condition}"
        description = (
            f"Téléphone {brand} {model} capacité {storage} Go en {condition.lower()}. "
            f"Vendu avec boîte et chargeur d'origine à {city['name']}."
        )
        attributes = {
            "brand": brand,
            "model": model,
            "storage_gb": storage,
            "condition": condition,
        }

    elif category == "emploi":
        job = random.choice(JOB_TITLES)
        contract = random.choice(CONTRACTS)
        sector = random.choice(SECTORS)
        remote = random.choice([True, False])
        price = random.randint(5000, 30000)  # Salaire mensuel en MAD
        title = f"{job} ({contract}) - {city['name']}"
        description = (
            f"Nous recrutons un(e) {job} en {contract} dans le secteur {sector}. "
            f"Poste basé à {city['name']}. Télétravail : {'oui' if remote else 'non'}."
        )
        attributes = {
            "contract_type": contract,
            "sector": sector,
            "remote": remote,
            "experience_years": random.randint(0, 8),
        }

    else:  # meubles
        item, materials = random.choice(FURNITURE_ITEMS)
        material = random.choice(materials)
        condition = random.choice(CONDITIONS)
        price = random.randint(400, 12000)
        title = f"{item} en {material.lower()} - {condition}"
        description = (
            f"Vends {item.lower()} en {material.lower()}, {condition.lower()}. "
            f"À récupérer sur place à {city['name']}."
        )
        attributes = {
            "furniture_type": item,
            "material": material,
            "condition": condition,
        }

    return {
        "title": title,
        "description": description,
        "category": category,
        "price": price,
        "city": city["name"],
        "location": {
            "type": "Point",
            "coordinates": jitter_coords(city["coords"]),
        },
        "seller_id": random.choice(user_ids),
        "created_at": created_at,
        "attributes": attributes,
    }


def main():
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]

    print("🧹 Nettoyage des collections...")
    db.users.drop()
    db.listings.drop()
    db.messages.drop()

    # 1. Création de 1 000 utilisateurs
    print("Génération de 1 000 utilisateurs...")
    users = [
        {
            "name": fake.name(),
            "email": fake.unique.email(),
            "phone": fake.phone_number(),
            "city": random.choice(CITIES)["name"],
            "created_at": datetime.now(timezone.utc),
        }
        for _ in range(1000)
    ]
    user_ids = db.users.insert_many(users).inserted_ids

    # 2. Création des index MongoDB (pour la comparaison avec Elasticsearch)
    print("Création des index MongoDB...")
    db.listings.create_index(
        [("title", TEXT), ("description", TEXT)],
        default_language="french",
        name="idx_text_fr",
    )
    db.listings.create_index([("location", GEOSPHERE)], name="idx_geo")
    db.listings.create_index(
        [("category", ASCENDING), ("price", ASCENDING)],
        name="idx_cat_price",
    )

    # 3. Insertion en bulk de 50 000 annonces
    total = 50_000
    batch_size = 5_000
    start = time.time()

    print(f"Insertion de {total} annonces par lots de {batch_size}...")
    for i in range(0, total, batch_size):
        batch = [generate_listing(user_ids) for _ in range(batch_size)]
        db.listings.insert_many(batch, ordered=False)
        print(f"   → {i + batch_size} / {total} insérées")

    elapsed = round(time.time() - start, 2)
    print(f"Terminé en {elapsed}s !")


if __name__ == "__main__":
    main()