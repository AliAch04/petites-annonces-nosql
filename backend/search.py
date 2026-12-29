import time
from typing import Literal
from elasticsearch import Elasticsearch, ApiError
from elastic_transport import TransportError
from fastapi import APIRouter, HTTPException, Query
from .scripts.settings import ES_URL, INDEX_NAME

router = APIRouter()
es = Elasticsearch(ES_URL, request_timeout=8, max_retries=0)
FACETS = {
    "voitures": ["brand", "fuel", "transmission", "year"],
    "telephones": ["brand", "storage_gb", "condition"],
    "meubles": ["material", "furniture_type", "condition"],
    "emploi": ["sector", "contract_type", "remote"],
}


@router.get("/api/search/es")
def search_es(
    q: str = Query("", max_length=200), category: str = "", city: str = "",
    min_price: int | None = Query(None, ge=0), max_price: int | None = Query(None, ge=0),
    lon: float | None = Query(None, ge=-180, le=180),
    lat: float | None = Query(None, ge=-90, le=90),
    radius_km: float | None = Query(None, gt=0, le=20000),
    limit: int = Query(20, ge=1, le=100), page: int = Query(1, ge=1),
    sort: Literal["relevance", "recent", "price_asc", "price_desc", "distance"] = "relevance",
    facet: list[str] = Query(default=[]), with_facets: bool = False,
):
    start = time.perf_counter()
    point = {"lon": lon, "lat": lat}
    if (lon is None) != (lat is None) or ((radius_km or sort == "distance") and lat is None):
        raise HTTPException(422, "Indiquer longitude et latitude.")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "Prix minimum supérieur au maximum.")
    if page * limit > 10000:
        raise HTTPException(422, "Affiner les filtres au-delà de 10 000 résultats.")
    fields = {"category": "category", "city": "city"}
    fields.update({k: "attributes." + k for k in FACETS.get(category, [])})
    filters = [{"term": {k: v}} for k, v in (("city", city), ("category", category)) if v]
    for item in facet:
        key, sep, value = item.partition(":")
        if key not in FACETS.get(category, []) or not sep or not value:
            raise HTTPException(422, "Facette invalide pour cette catégorie.")
        filters.append({"term": {fields[key]: value}})
    bounds = {k: v for k, v in (("gte", min_price), ("lte", max_price)) if v is not None}
    if bounds:
        filters.append({"range": {"price": bounds}})
    if radius_km:
        filters.append({"geo_distance": {"distance": f"{radius_km}km", "location": point}})
    query = {"filter": filters}
    if q.strip():
        query["must"] = [{"multi_match": {
            "query": q.strip(), "fields": ["title^3", "description"],
            "fuzziness": "AUTO", "minimum_should_match": "75%"
        }}]
    orders = {
        "recent": {"created_at": "desc"}, "price_asc": {"price": "asc"},
        "price_desc": {"price": "desc"},
        "distance": {"_geo_distance": {"location": point, "order": "asc", "unit": "m"}},
        "relevance": "_score" if q.strip() else {"created_at": "desc"}
    }
    args = dict(index=INDEX_NAME, query={"bool": query}, size=limit, from_=(page-1)*limit,
                sort=[orders[sort]], track_total_hits=True, allow_partial_search_results=False)
    if with_facets:
        args["aggs"] = {k: {"terms": {"field": field, "size": 30}} for k, field in fields.items()}
    if q.strip():
        args["highlight"] = {"fields": {"title": {"number_of_fragments": 0},
                                       "description": {"number_of_fragments": 1}},
                             "pre_tags": ["<mark>"], "post_tags": ["</mark>"]}
    try:
        data = es.search(**args)
    except (ApiError, TransportError) as exc:
        raise HTTPException(503, "Vérifier Elasticsearch et le mapping de listings.") from exc
    results = []
    for hit in data["hits"]["hits"]:
        row = {**hit["_source"], "_id": hit["_id"], "score": hit.get("_score"),
               "highlight": hit.get("highlight", {})}
        if sort == "distance":
            row["distance_m"] = hit["sort"][0]
        results.append(row)
    facets = {k: [{"value": b.get("key_as_string", str(b["key"])), "count": b["doc_count"]}
                  for b in agg["buckets"]] for k, agg in data.get("aggregations", {}).items()}
    return {"engine": "elasticsearch", "elapsed_ms": round((time.perf_counter()-start)*1000, 2),
            "count": len(results), "total": data["hits"]["total"]["value"],
            "results": results, "facets": facets, "page": page}
