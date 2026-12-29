# Plateforme de Petites Annonces (MongoDB + Elasticsearch)

Projet NoSQL démontrant la complémentarité entre une base orientée document (**MongoDB**) pour le stockage polymorphe et un moteur de recherche (**Elasticsearch**) pour la recherche plein texte tolérante aux fautes, les facettes dynamiques et la géolocalisation.

## Binôme

* **Achenan Ali**
* **Lamrini Ishak**

## Architecture

* **MongoDB (Replica Set)** : Base principale (annonces polymorphes, utilisateurs, messages) + *Change Streams*.
* **Elasticsearch 8** : Indexation temps réel, analyseur français personnalisé (accents, pluriels, élisions), recherche *fuzzy*, facettes (`aggs`) et tri par distance (`geo_distance`).
* **Kibana** : Visualisation et console Dev Tools.

## Démarrage rapide

### Prérequis

* [Docker](https://www.docker.com/) & Docker Compose
* Python 3.11 ou supérieur

### 1. Lancer les bases de données

```bash
docker compose up -d
```
### 2. Vérifier les services

* Elasticsearch : http://localhost:9200
* Kibana : http://localhost:5601
* MongoDB : mongodb://localhost:27017/?replicaSet=rs0

## Recherche et comparaison

Depuis la racine, avec Docker Desktop en mode Linux.
Les scripts Python tournent sur Windows. Les variables MONGO_URI et ES_URL permettent
de remplacer les adresses locales dans backend/scripts/settings.py.

```powershell
docker compose up -d
docker compose ps -a
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
docker exec annonces_mongo mongosh --quiet --eval "db.getSiblingDB('petites_annonces').listings.countDocuments({})"
```

Attendre les services sains et rs0 PRIMARY. Un arrêt de mongo-init avec le code 0 est normal.
Si la base est neuve et jetable, générer les annonces avec
`python backend/scripts/seed_mongo.py` dans le venv. **Ce script efface users, messages et listings.**
Conserver les données existantes si elles sont déjà chargées.

### Première synchronisation

Arrêter toute autre instance du consommateur avant un Bulk. Pour une première installation,
utiliser un index vide ou les mêmes identifiants MongoDB. Le Bulk remplace les documents
de même identifiant et ne supprime jamais les anciens identifiants orphelins.

```powershell
.\.venv\Scripts\python.exe backend/scripts/create_index.py
.\.venv\Scripts\python.exe backend/scripts/bulk_sync.py
.\.venv\Scripts\python.exe backend/scripts/change_stream.py
```

Laisser le dernier processus actif. Dans un deuxième terminal à la racine, lancer
`.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload`.
Ouvrir [la recherche](http://127.0.0.1:8000/recherche/) ou [Swagger](http://127.0.0.1:8000/docs).
Aux prochains démarrages, relancer Docker, le consommateur et FastAPI. Le Bulk est inutile
si le checkpoint est valide et que l'index existe toujours.

Après le premier Bulk, on peut lancer ensemble le consommateur et FastAPI avec
` .\.venv\Scripts\python.exe backend/run_local.py` depuis la racine. Arrêter au préalable
les instances lancées séparément. Ctrl+C arrête les deux processus.
Le lien [Publier](http://127.0.0.1:8000/recherche/publish.html) ouvre le formulaire
adapté à chaque catégorie. La mise en forme de cette page utilise le CDN Tailwind.

Le premier Bulk enregistre dans petites_annonces.sync_state une heure MongoDB prise avant la lecture.
Le consommateur reprend depuis cette heure puis depuis le dernier jeton validé. Une écriture
rejouée conserve le même identifiant. Les suppressions répétées sont tolérées.
En cas d'expiration de l'oplog, de recréation de la collection ou de remplacement du jeu de données,
arrêter les écritures et le consommateur, sauvegarder les données, reconstruire un index
listings vide avec le mapping fourni et réinitialiser uniquement le document sync_state
d'identifiant listings avant de refaire la première synchronisation. Ne pas effacer le volume MongoDB.

### Contrôles

Dans un troisième terminal avec le venv activé, exécuter les commandes suivantes.

```powershell
python backend/scripts/check_sync.py
python backend/scripts/benchmark.py
python -m unittest discover -s tests -v
```

Le premier contrôle crée une annonce temporaire via FastAPI, vérifie sa visibilité et son prix
dans Elasticsearch, puis supprime uniquement cet identifiant et vérifie sa disparition.
Les tests unitaires simulent les deux bases. Dans Kibana, vérifier aussi `GET /listings/_count`
et comparer quelques identifiants avec MongoDB après rattrapage des événements.

### Requêtes et mesures

- `GET /api/search/es?q=Renaut&category=voitures&city=Fès&min_price=50000&with_facets=true`
- `GET /api/search/es?lat=34.0331&lon=-5.0003&radius_km=20&sort=distance`
- Les attributs se filtrent avec `facet=brand:Renault` pour les voitures. Répéter le paramètre pour combiner des attributs. Les facettes sont calculées après filtrage.
- Le titre compte triple. Le texte utilise french_custom et la tolérance AUTO. Les villes sont des mots-clés exacts. Le tri accepte relevance, recent, price_asc, price_desc et distance.
- count désigne la taille de la page et total le nombre de résultats Elasticsearch. Pagination limitée aux 10 000 premiers résultats.
- Le comparateur applique les critères communs et désactive les facettes spécifiques. Chaque durée est mesurée par le backend sur une requête. Utiliser le benchmark répété pour étudier la latence.
- Évaluer chaque moteur sur la même intention en cochant les annonces pertinentes. La précision à 5 vaut le nombre de cases cochées divisé par cinq. Elle est provisoire tant que la notation est incomplète. Un changement de recherche réinitialise les notes.
- Avec un rayon, MongoDB applique une expression régulière après la recherche géographique. Comparer la recherche textuelle seule pour isoler l'index MongoDB text.
