\# Plateforme de Petites Annonces — MongoDB + Elasticsearch



Projet NoSQL démontrant la complémentarité entre une base orientée document (\*\*MongoDB\*\*) pour le stockage polymorphe et un moteur de recherche (\*\*Elasticsearch\*\*) pour la recherche plein texte tolérante aux fautes, les facettes dynamiques et la géolocalisation.



\## Binôme

\* \*\*Achenan Ali\*\*

\* \*\*Lamrini Ishak\*\*



\## Architecture

\* \*\*MongoDB (Replica Set)\*\* : Base principale (annonces polymorphes, utilisateurs, messages) + \*Change Streams\*.

\* \*\*Elasticsearch 8\*\* : Indexation temps réel, analyseur français personnalisé (accents, pluriels, élisions), recherche \*fuzzy\*, facettes (`aggs`) et tri par distance (`geo\_distance`).

\* \*\*Kibana\*\* : Visualisation et console Dev Tools.



\## Démarrage rapide



\### Prérequis

\* \[Docker](https://www.docker.com/) \& Docker Compose

\* Python 3.11+ (ou Node.js 20+)



\### 1. Lancer les bases de données

```bash

docker compose up -d

