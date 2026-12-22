import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from fastapi import FastAPI, Query
from pydantic import BaseModel
from pymongo import MongoClient

app = FastAPI(title="API Petites Annonces — MongoDB + Elasticsearch")

MONGO_URI = "mongodb://localhost:27017/?replicaSet=rs0"
client = MongoClient(MONGO_URI)
db = client["petites_annonces"]


class ListingCreate(BaseModel):
    title: str
    description: str
    category: str
    price: int
    city: str
    lon: float
    lat: float
    attributes: Dict[str, Any] = {}


@app.post("/api/listings")
def create_listing(payload: ListingCreate):
    doc = {
        "title": payload.title,
        "description": payload.description,
        "category": payload.category,
        "price": payload.price,
        "city": payload.city,
        "location": {"type": "Point", "coordinates": [payload.lon, payload.lat]},
        "created_at": datetime.now(timezone.utc),
        "attributes": payload.attributes,
    }
    res = db.listings.insert_one(doc)
    return {"id": str(res.inserted_id), "status": "created"}


@app.get("/api/search/mongo")
def search_mongo(
    q: Optional[str] = Query(None, description="Recherche plein texte"),
    category: Optional[str] = None,
    city: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    lon: Optional[float] = None,
    lat: Optional[float] = None,
    radius_km: Optional[float] = None,
    limit: int = 20,
):
    start = time.perf_counter()

    # Construction des filtres classiques
    match_filter: Dict[str, Any] = {}
    if category:
        match_filter["category"] = category
    if city:
        match_filter["city"] = city
    if min_price is not None or max_price is not None:
        match_filter["price"] = {}
        if min_price is not None:
            match_filter["price"]["$gte"] = min_price
        if max_price is not None:
            match_filter["price"]["$lte"] = max_price

    # Attention : dans MongoDB, $geoNear doit être la 1re étape du pipeline
    # et ne peut pas être combiné directement avec $text dans le même stage.
    if lon is not None and lat is not None and radius_km is not None:
        pipeline = [
            {
                "$geoNear": {
                    "near": {"type": "Point", "coordinates": [lon, lat]},
                    "distanceField": "distance_m",
                    "maxDistance": radius_km * 1000,
                    "query": match_filter,
                    "spherical": True,
                }
            }
        ]
        if q:
            # Filtre regex basique en complément du geoNear (limite connue de MongoDB)
            pipeline.append({
                "$match": {
                    "$or": [
                        {"title": {"$regex": q, "$options": "i"}},
                        {"description": {"$regex": q, "$options": "i"}},
                    ]
                }
            })
        pipeline.append({"$limit": limit})
        cursor = db.listings.aggregate(pipeline)
    else:
        if q:
            match_filter["$text"] = {"$search": q}
            cursor = (
                db.listings.find(match_filter, {"score": {"$meta": "textScore"}})
                .sort([("score", {"$meta": "textScore"})])
                .limit(limit)
            )
        else:
            cursor = db.listings.find(match_filter).sort("created_at", -1).limit(limit)

    results = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        if "seller_id" in doc:
            doc["seller_id"] = str(doc["seller_id"])
        results.append(doc)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    return {
        "engine": "mongodb",
        "elapsed_ms": elapsed_ms,
        "count": len(results),
        "results": results,
    }