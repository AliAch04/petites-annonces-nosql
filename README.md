# Souk — Plateforme de Petites Annonces (MongoDB + Elasticsearch)

Projet NoSQL démontrant la complémentarité entre une base orientée document (**MongoDB**) pour le stockage polymorphe et un moteur de recherche (**Elasticsearch 8**) pour la recherche plein texte tolérante aux fautes, les facettes dynamiques et la géolocalisation.

## Binôme

- **Achenan Ali**
- **Lamrini Ishak**

## Architecture

- **MongoDB (Replica Set `rs0`)** : base principale (`petites_annonces` : collections `listings`, `users`, `messages`, `sync_state`) + *Change Streams* pour la réplication temps réel.
- **Elasticsearch 8** : indexation temps réel, analyseur français personnalisé (`french_custom` : accents, pluriels, élisions), recherche *fuzzy* (`AUTO`), surbrillance (`<mark>`), facettes (`aggs`) et filtrage/tri par distance (`geo_distance`).
- **Kibana** : visualisation et console Dev Tools.
- **Backend FastAPI** : API REST (CRUD + recherche comparée MongoDB / Elasticsearch) et montage statique de l'interface web sur `/recherche`.
- **Frontend (`backend/web/`)** : interface de recherche avec facettes dynamiques, filtre géographique, **comparateur côte à côte MongoDB vs Elasticsearch** (avec calcul de précision@5) et **modale de publication** d'annonce (plus page dédiée `publish.html`).

---

## Prérequis

- [Docker](https://www.docker.com/) & Docker Compose (Docker Desktop en mode **Linux containers**)
- **Python 3.11** ou supérieur

> Les variables d'environnement `MONGO_URI` et `ES_URL` permettent de remplacer les adresses locales définies dans `backend/scripts/settings.py`.

---

## Installation et premier lancement (guide jury)

Exécutez toutes les commandes depuis la **racine du dépôt**.

### 1. Cloner le projet et créer l'environnement Python

```bash
git clone https://github.com/AliAch04/petites-annonces-nosql.git
cd petites-annonces-nosql
python -m venv .venv
```

Activer l'environnement virtuel selon votre terminal :

| Environnement | Commande d'activation |
| --- | --- |
| **Windows PowerShell** | `.\.venv\Scripts\Activate.ps1` |
| **Windows Git Bash** | `source .venv/Scripts/activate` |
| **Linux / macOS** | `source .venv/bin/activate` |

Installer les dépendances :

```bash
pip install -r backend/requirements.txt
```

### 2. Démarrer Docker (MongoDB, Elasticsearch, Kibana)

```bash
docker compose up -d
docker compose ps -a
```

Attendre que les services soient sains et que le replica set `rs0` soit **`PRIMARY`**.  
*(Un arrêt du conteneur `mongo-init` avec le code `0` est tout à fait normal.)*

### 3. Vérifier la base et générer les données (si base neuve)

Vérifier si la collection contient déjà des annonces :

```bash
docker exec annonces_mongo mongosh --quiet --eval "db.getSiblingDB('petites_annonces').listings.countDocuments({})"
```

- Si la base est **vide et neuve**, générer le jeu de données (~50 000 annonces polymorphes : voitures, téléphones, emploi, meubles) :

```bash
python backend/scripts/seed_mongo.py
```

> **Attention :** `seed_mongo.py` efface les collections `users`, `messages` et `listings`. Conservez les données existantes si elles sont déjà chargées.

### 4. Créer l'index Elasticsearch et effectuer la première synchronisation

Arrêtez toute autre instance éventuelle du consommateur *Change Streams* avant un Bulk. Utilisez un index vide (ou les mêmes identifiants MongoDB) : le Bulk remplace les documents de même identifiant et ne supprime pas les anciens identifiants orphelins.

```bash
python backend/scripts/create_index.py
python backend/scripts/bulk_sync.py
```

*(À titre indicatif, la synchronisation initiale de 50 001 annonces prend environ 11 secondes avec 0 échec.)*

### 5. Lancer l'application

#### Option recommandée (tout-en-un)

Une fois le premier Bulk terminé, une seule commande lance ensemble le consommateur *Change Streams* et le serveur FastAPI :

```bash
python backend/run_local.py
```

`Ctrl+C` arrête proprement les deux processus.  
*(Assurez-vous qu'aucun autre `uvicorn` ou `change_stream.py` ne tourne déjà en parallèle.)*

#### Option manuelle (2 terminaux séparés)

- **Terminal 1** (écoute temps réel MongoDB → Elasticsearch, à laisser actif) :
  ```bash
  python backend/scripts/change_stream.py
  ```
- **Terminal 2** (API FastAPI + interface web) :
  ```bash
  python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
  ```

---

## Accès aux interfaces et services

| Service | URL | Description |
| --- | --- | --- |
| **Application web (Souk)** | http://127.0.0.1:8000/recherche/ | Recherche, facettes, filtre géo, comparateur MongoDB/ES et bouton **Publier** (modale) |
| **Publication (page dédiée)** | http://127.0.0.1:8000/recherche/publish.html | Formulaire standalone par catégorie *(mise en forme via le CDN Tailwind)* |
| **Documentation API (Swagger)** | http://127.0.0.1:8000/docs | Test interactif des endpoints REST |
| **Elasticsearch** | http://localhost:9200 | Vérification REST de l'index `listings` |
| **Kibana** | http://localhost:5601 | Visualisation et console Dev Tools (`GET /listings/_count`) |
| **MongoDB** | `mongodb://localhost:27017/?replicaSet=rs0` | Connexion directe au Replica Set |

### Aux prochains démarrages

Le Bulk n'est **plus nécessaire** tant que le checkpoint `sync_state` est valide et que l'index `listings` existe toujours :

```bash
docker compose up -d
python backend/run_local.py
```

---

## Scénario de test rapide (pour le jury)

1. **Recherche tolérante aux fautes** : ouvrir http://127.0.0.1:8000/recherche/, cliquer sur **Comparateur (Mongo / ES)** puis chercher `Peugot essance`. MongoDB renvoie **0 résultat**, Elasticsearch retourne des résultats pertinents avec surbrillance `<mark>`.
2. **Facettes et géolocalisation** : revenir sur **Annonces**, filtrer par catégorie/ville/budget ou saisir un rayon en km (ex. 20 km autour de Rabat).
3. **Synchronisation temps réel** : cliquer sur **Publier**, créer une annonce avec un titre unique (ex. `Peugeot Jury2026`), puis la rechercher dans la barre de recherche. Le terminal `run_local.py` affiche l'événement `insert` et l'annonce remonte dans Elasticsearch.

---

## Contrôles et tests automatisés

Avec l'environnement virtuel activé, **Docker**, **FastAPI** et le **consommateur Change Streams** actifs (ex. via `run_local.py`), lancer dans un autre terminal :

```bash
python backend/scripts/check_sync.py
python backend/scripts/benchmark.py
python -m unittest discover -s tests -v
```

- `check_sync.py` crée une annonce temporaire via FastAPI, vérifie son apparition et sa mise à jour de prix dans Elasticsearch, la supprime puis vérifie sa disparition.
- `benchmark.py` compare MongoDB et Elasticsearch sur 5 scénarios et génère `benchmark_results.png`.
- Les tests unitaires (`unittest`) simulent les deux bases.
- Dans Kibana Dev Tools, vous pouvez également vérifier `GET /listings/_count` et comparer quelques identifiants avec MongoDB.

---

## Résultats du Benchmark (MongoDB vs Elasticsearch)

Mesures obtenues en local sur **50 001 annonces** :

| Scénario | Mongo P50 | Mongo P95 | Mongo Hits | ES P50 | ES P95 | ES Hits |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Texte exact** | 13.57 ms | 16.37 ms | 20 | 131.44 ms | 228.41 ms | 20 |
| **2. Faute de frappe (Fuzzy)** | 2.83 ms | 4.37 ms | **0** | 92.89 ms | 142.31 ms | **20** |
| **3. Accents & Pluriels** | 50.5 ms | 68.61 ms | 20 | 133.54 ms | 151.66 ms | 20 |
| **4. Prix + Ville + Catégorie** | 11.77 ms | 21.31 ms | 20 | 62.6 ms | 69.68 ms | 20 |
| **5. Geo (20 km Rabat) + Texte + Prix** | 34.58 ms | 40.63 ms | 20 | 123.7 ms | 142.01 ms | 20 |

![Résultats du benchmark MongoDB vs Elasticsearch](benchmark_results.png)

### Analyse rapide

- **Pertinence** : sur une faute de frappe (`Peugot essance`), MongoDB renvoie **0 résultat**, alors qu'Elasticsearch identifie les annonces pertinentes (`5 064` au total dans la base sur cet exemple) avec scoring et surbrillance `<mark>`.
- **Latence locale** : sur un seul nœud Docker en local, Elasticsearch effectue davantage de calculs par requête (scoring BM25, tolérance *fuzzy*, surbrillance, comptage exact du `total` et facettes), ce qui explique des temps P50/P95 plus élevés que MongoDB sur ce volume de 50 000 documents.

---

## Référence API et règles de recherche

Exemples de requêtes :

- Recherche fuzzy + filtres + facettes :
  ```http
  GET /api/search/es?q=Renaut&category=voitures&city=Fès&min_price=50000&with_facets=true
  ```
- Recherche géographique (tri par distance) :
  ```http
  GET /api/search/es?lat=34.0331&lon=-5.0003&radius_km=20&sort=distance
  ```
- Vérification faute de frappe :
  ```http
  GET /api/search/es?q=Peugot%20essance&limit=2
  ```

Points techniques :

- **Facettes** : filtrage des attributs via `facet=brand:Renault` (paramètre répétable pour combiner plusieurs attributs). Les facettes sont calculées après filtrage.
- **Pertinence et champs** : le titre compte triple (`×3`). Le texte utilise `french_custom` et la tolérance *fuzzy* `AUTO`. Les villes sont indexées en mots-clés exacts.
- **Tris acceptés** : `relevance`, `recent`, `price_asc`, `price_desc` et `distance`.
- **Pagination** : `count` correspond au nombre d'éléments sur la page courante et `total` au nombre total de résultats Elasticsearch (pagination limitée aux **10 000** premiers résultats).
- **Comparateur** : applique les critères communs et désactive les facettes spécifiques. Chaque durée est mesurée côté backend sur une requête (utiliser `benchmark.py` pour la latence répétée). La **précision@5** vaut le nombre de cases cochées divisé par 5 (réinitialisée à chaque changement de recherche).
- **Limite MongoDB géo + texte** : avec un rayon, MongoDB applique une expression régulière après la recherche géographique et trie par distance. Comparer la recherche textuelle seule pour isoler l'index MongoDB `text`.

---

## Reprise de synchronisation (*Change Streams*)

Le premier Bulk enregistre dans `petites_annonces.sync_state` une heure MongoDB prise avant la lecture. Le consommateur (`change_stream.py`) reprend depuis cette heure puis depuis le dernier jeton validé (*resume token*). Une écriture rejouée conserve le même identifiant et les suppressions répétées sont tolérées.

**En cas d'expiration de l'oplog, de recréation de la collection ou de remplacement du jeu de données :**
1. Arrêter les écritures et le consommateur.
2. Sauvegarder les données si nécessaire.
3. Reconstruire un index `listings` vide avec le mapping fourni (`create_index.py`).
4. Réinitialiser **uniquement** le document `sync_state` d'identifiant `listings` *(ne pas effacer le volume MongoDB)*.
5. Relancer `bulk_sync.py`, puis le consommateur (`run_local.py` ou `change_stream.py`).

---

## Dépannage fréquent

- **Erreur `index_not_found_exception` sur `/api/search/es`** : l'index `listings` n'a pas encore été créé sur votre machine. Lancez `python backend/scripts/create_index.py` puis `python backend/scripts/bulk_sync.py`.
- **Port `8000` déjà utilisé (`Errno 10048` / `WinError 10048`)** : un autre `uvicorn` ou `run_local.py` tourne déjà. Arrêtez l'ancien terminal avec `Ctrl+C` (ou sous Git Bash : `netstat -ano | grep ":8000"` puis `taskkill //PID <PID> //F`).
- **Plusieurs consommateurs actifs** : `change_stream.py` est prévu pour **un seul consommateur par index**. Ne le lancez pas en même temps que `run_local.py`.
- **Erreur 404 sur `/api/...` en ouvrant `index.html`** : ne servez pas `backend/web/` avec un serveur séparé (`http.server`). Passez toujours par FastAPI sur http://127.0.0.1:8000/recherche/.
