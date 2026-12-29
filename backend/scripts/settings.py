import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true")
ES_URL = os.getenv("ES_URL", "http://127.0.0.1:9200")
DB_NAME = "petites_annonces"
INDEX_NAME = "listings"


def source(doc):
    data = dict(doc)
    data.pop("_id")
    if data.get("seller_id") is not None:
        data["seller_id"] = str(data["seller_id"])
    if data.get("location"):
        lon, lat = data["location"]["coordinates"]
        data["location"] = {"lon": lon, "lat": lat}
    return data
