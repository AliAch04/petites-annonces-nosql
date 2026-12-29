import unittest
from unittest.mock import Mock, patch
from bson import ObjectId
from fastapi.testclient import TestClient
from backend.main import app
from backend.scripts.change_stream import apply_event, consume
from backend.scripts.settings import source
from backend.scripts.benchmark import SCENARIOS

DOC = {"_id": ObjectId(), "title": "Renault", "seller_id": ObjectId(),
       "location": {"type": "Point", "coordinates": [-5, 34]}}
HITS = {"hits": {"total": {"value": 42}, "hits": [
    {"_id": str(DOC["_id"]), "_source": source(DOC), "sort": [123],
     "highlight": {"title": ["<mark>Renault</mark>"]}}]},
    "aggregations": {"brand": {"buckets": [{"key": "Renault", "doc_count": 42}]}}}


class Search(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)

    def test_publish_page(self):
        self.assertIn('href="publish.html"', self.api.get("/recherche/").text)
        page = self.api.get("/recherche/publish.html")
        self.assertEqual(page.status_code, 200)
        self.assertIn('"/api/listings"', page.text)

    @patch("backend.main.db")
    def test_invalid_listing(self, db):
        listing = dict(title="Test", description="Test", price=100, city="Fès",
                       category="voitures", lat=34, lon=-5)
        for invalid in (dict(lat=91), dict(lon=-181), dict(price=-1), dict(price=2**31)):
            with self.subTest(invalid=invalid):
                response = self.api.post("/api/listings", json=listing | invalid)
                self.assertEqual(response.status_code, 422)
        response = self.api.put(f"/api/listings/{DOC['_id']}", json={"lon": 2, "price": 12})
        self.assertEqual(response.status_code, 422)
        db.listings.insert_one.assert_not_called()
        db.listings.update_one.assert_not_called()

    @patch("backend.search.es.search", return_value=HITS)
    def test_benchmark(self, search):
        for scenario in SCENARIOS:
            r = self.api.get("/api/search/es", params=scenario["params"])
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["count"], 1)
            self.assertEqual(r.json()["total"], 42)
            self.assertIn("elapsed_ms", r.json())
        filters = search.call_args.kwargs["query"]["bool"]["filter"]
        self.assertTrue(any("geo_distance" in item for item in filters))

    @patch("backend.search.es.search", return_value=HITS)
    def test_facets(self, search):
        r = self.api.get("/api/search/es?q=Renaut&category=voitures&facet=brand:Renault"
                         "&with_facets=true&page=2&sort=distance&lon=-5&lat=34")
        self.assertEqual(r.json()["results"][0]["distance_m"], 123)
        self.assertEqual(r.json()["facets"]["brand"][0]["count"], 42)
        args = search.call_args.kwargs
        self.assertEqual(args["from_"], 20)
        self.assertIn("brand", args["aggs"])
        self.assertEqual(args["query"]["bool"]["must"][0]["multi_match"]["fuzziness"], "AUTO")

    def test_invalid(self):
        for params in ("radius_km=10", "lat=95", "min_price=8&max_price=2",
                       "facet=unknown:1", "limit=0", "page=99999", "sort=distance"):
            self.assertEqual(self.api.get("/api/search/es?"+params).status_code, 422)

    def test_page(self):
        self.assertEqual(self.api.get("/recherche/").status_code, 200)


class Sync(unittest.TestCase):
    def test_writes_and_delete(self):
        es = Mock()
        event = {"documentKey": {"_id": DOC["_id"]}, "fullDocument": DOC}
        for op in ("insert", "replace", "update"):
            apply_event(es, dict(event, operationType=op))
            es.index.assert_called_with(index="listings", id=str(DOC["_id"]), document=source(DOC))
        self.assertEqual(source(DOC)["location"], {"lon": -5, "lat": 34})
        es.options.return_value.delete.return_value = {"result": "not_found"}
        apply_event(es, dict(event, operationType="delete"))
        es.options.return_value.delete.assert_called_once()

    def test_resume(self):
        from unittest.mock import MagicMock
        db, es = MagicMock(), Mock()
        db.sync_state.find_one.return_value = {"token": {"_data": "old"}}
        stream = db.listings.watch.return_value.__enter__.return_value
        stream.resume_token = {"_data": "new"}
        stream.try_next.side_effect = [{"documentKey": {"_id": DOC["_id"]},
                                       "operationType": "insert", "fullDocument": DOC}, KeyboardInterrupt]
        es.index.side_effect = ValueError("failed")
        with self.assertRaises(ValueError):
            consume(db, es)
        db.sync_state.replace_one.assert_not_called()
        es.index.side_effect = None
        stream.try_next.reset_mock()
        stream.try_next.side_effect = [{"documentKey": {"_id": DOC["_id"]},
                                       "operationType": "insert", "fullDocument": DOC}, KeyboardInterrupt]
        with self.assertRaises(KeyboardInterrupt):
            consume(db, es)
        db.listings.watch.assert_called_with(full_document="updateLookup", resume_after={"_data":"old"})
        self.assertEqual(db.sync_state.replace_one.call_args.args[1]["token"], stream.resume_token)
