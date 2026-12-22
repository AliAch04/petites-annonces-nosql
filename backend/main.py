import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from pymongo import MongoClient

app = FastAPI(title="API Petites Annonces — MongoDB + Elasticsearch")

# Autorise les appels depuis un futur frontend (React, Next.js, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MONGO_URI = "mongodb://localhost:27017/?replicaSet=rs0"
client = MongoClient(MONGO_URI)
db = client["petites_annonces"]


# --- Utilitaires ---

def parse_object_id(id_str: str) -> ObjectId:
    try:
        return ObjectId(id_str)
    except InvalidId:
        raise HTTPException(status_code=400, detail=f"ID invalide : {id_str}")


def serialize_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Convertit les ObjectId MongoDB en chaînes JSON-compatibles."""
    if not doc:
        return doc
    for key in ("_id", "seller_id", "sender_id", "receiver_id", "listing_id"):
        if key in doc and isinstance(doc[key], ObjectId):
            doc[key] = str(doc[key])
    return doc


# --- Schémas Pydantic ---

class ListingCreate(BaseModel):
    title: str
    description: str
    category: str
    price: int
    city: str
    lon: float
    lat: float
    seller_id: Optional[str] = None
    attributes: Dict[str, Any] = {}


class ListingUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[int] = None
    city: Optional[str] = None
    lon: Optional[float] = None
    lat: Optional[float] = None
    attributes: Optional[Dict[str, Any]] = None


class UserCreate(BaseModel):
    name: str
    email: str
    phone: str
    city: str


class MessageCreate(BaseModel):
    listing_id: str
    sender_id: str
    receiver_id: str
    content: str


# --- Route racine ---

@app.get("/")
def root():
    return {"status": "API Petites Annonces en ligne", "docs": "/docs"}



# 1. CRUD ANNONCES (listings)

@app.post("/api/listings", status_code=201)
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
    if payload.seller_id:
        doc["seller_id"] = parse_object_id(payload.seller_id)

    res = db.listings.insert_one(doc)
    return {"id": str(res.inserted_id), "status": "created"}


@app.get("/api/listings/{listing_id}")
def get_listing(listing_id: str):
    oid = parse_object_id(listing_id)
    doc = db.listings.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Annonce introuvable")
    return serialize_doc(doc)


@app.put("/api/listings/{listing_id}")
def update_listing(listing_id: str, payload: ListingUpdate):
    oid = parse_object_id(listing_id)
    update_fields: Dict[str, Any] = {}

    if payload.title is not None:
        update_fields["title"] = payload.title
    if payload.description is not None:
        update_fields["description"] = payload.description
    if payload.price is not None:
        update_fields["price"] = payload.price
    if payload.city is not None:
        update_fields["city"] = payload.city
    if payload.lon is not None and payload.lat is not None:
        update_fields["location"] = {
            "type": "Point",
            "coordinates": [payload.lon, payload.lat],
        }
    if payload.attributes is not None:
        update_fields["attributes"] = payload.attributes

    if not update_fields:
        raise HTTPException(status_code=400, detail="Aucun champ à mettre à jour")

    update_fields["updated_at"] = datetime.now(timezone.utc)
    res = db.listings.update_one({"_id": oid}, {"$set": update_fields})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Annonce introuvable")

    updated = db.listings.find_one({"_id": oid})
    return serialize_doc(updated)


@app.delete("/api/listings/{listing_id}")
def delete_listing(listing_id: str):
    oid = parse_object_id(listing_id)
    res = db.listings.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Annonce introuvable")
    return {"id": listing_id, "status": "deleted"}


# 2. UTILISATEURS (users)

@app.post("/api/users", status_code=201)
def create_user(payload: UserCreate):
    doc = {
        "name": payload.name,
        "email": payload.email,
        "phone": payload.phone,
        "city": payload.city,
        "created_at": datetime.now(timezone.utc),
    }
    res = db.users.insert_one(doc)
    return {"id": str(res.inserted_id), "status": "created"}


@app.get("/api/users/{user_id}")
def get_user(user_id: str):
    oid = parse_object_id(user_id)
    user = db.users.find_one({"_id": oid})
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")
    return serialize_doc(user)


# 3. MESSAGES (messages)

@app.post("/api/messages", status_code=201)
def send_message(payload: MessageCreate):
    doc = {
        "listing_id": parse_object_id(payload.listing_id),
        "sender_id": parse_object_id(payload.sender_id),
        "receiver_id": parse_object_id(payload.receiver_id),
        "content": payload.content,
        "created_at": datetime.now(timezone.utc),
    }
    res = db.messages.insert_one(doc)
    return {"id": str(res.inserted_id), "status": "sent"}


@app.get("/api/messages")
def list_messages(
    listing_id: Optional[str] = None,
    user_id: Optional[str] = None,
    limit: int = 50,
):
    query: Dict[str, Any] = {}
    if listing_id:
        query["listing_id"] = parse_object_id(listing_id)
    if user_id:
        uid = parse_object_id(user_id)
        query["$or"] = [{"sender_id": uid}, {"receiver_id": uid}]

    cursor = db.messages.find(query).sort("created_at", -1).limit(limit)
    return [serialize_doc(m) for m in cursor]



# 4. RECHERCHE MONGODB (Benchmark)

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

    results = [serialize_doc(doc) for doc in cursor]
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

    return {
        "engine": "mongodb",
        "elapsed_ms": elapsed_ms,
        "count": len(results),
        "results": results,
    }