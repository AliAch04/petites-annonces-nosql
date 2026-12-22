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
* Python 3.11+ (ou Node.js 20+)

### 1. Lancer les bases de données

```bash
docker compose up -d
```
### 2. Vérifier les services

* Elasticsearch : http://localhost:9200
* Kibana : http://localhost:5601
* MongoDB : mongodb://localhost:27017/?replicaSet=rs0

## 🎯 Fonctionnalités prévues

- [x] Infrastructure Docker (MongoDB Replica Set + Elasticsearch + Kibana)
- [ ] Modèle polymorphe (Voitures, Téléphones, Emploi, Meubles)
- [ ] Génération de 50 000 annonces réalistes
- [ ] Synchronisation MongoDB → Elasticsearch (Bulk + Change Streams)
- [ ] Analyseur français + recherche avancée (prix, ville, rayon km, facettes)
- [ ] Comparateur de pertinence et de latence (MongoDB `$text` vs Elasticsearch)
---
