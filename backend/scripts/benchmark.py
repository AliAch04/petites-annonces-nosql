import statistics
import time
import requests

BASE_URL = "http://127.0.0.1:8000"
ITERATIONS = 15  # Nombre d'exécutions par scénario 

# Scénarios alignés avec les données générées dans seed_mongo.py
SCENARIOS = [
    {
        "name": "1. Texte exact",
        "params": {"q": "Peugeot 208", "limit": 20},
    },
    {
        "name": "2. Faute de frappe (Fuzzy)",
        "params": {"q": "Peugot essance", "limit": 20},
    },
    {
        "name": "3. Accents & Pluriels",
        "params": {"q": "telephones neufs", "limit": 20},
    },
    {
        "name": "4. Prix + Ville + Catégorie",
        "params": {
            "q": "Canapé",
            "category": "meubles",
            "city": "Casablanca",
            "min_price": 1000,
            "max_price": 8000,
            "limit": 20,
        },
    },
    {
        "name": "5. Geo (20km Rabat) + Texte + Prix",
        "params": {
            "q": "Renault",
            "lon": -6.8498,
            "lat": 34.0209,
            "radius_km": 20,
            "max_price": 250000,
            "limit": 20,
        },
    },
]


def percentile(data, p):
    """Calcule le percentile p (50 ou 95) d'une liste triée."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_data) - 1)
    if f == c:
        return sorted_data[f]
    return sorted_data[f] + (sorted_data[c] - sorted_data[f]) * (k - f)


def check_endpoint(path):
    """Vérifie si l'endpoint est disponible avant de lancer le benchmark."""
    try:
        r = requests.get(f"{BASE_URL}{path}", params={"limit": 1}, timeout=3)
        return r.status_code == 200
    except requests.RequestException:
        return False


HEADERS = {"Connection": "close"}

def run_engine_benchmark(path, params, iterations):
    latencies = []
    last_count = 0
    errors = 0

    # Warmup protégé
    try:
        requests.get(f"{BASE_URL}{path}", params=params, headers=HEADERS, timeout=10)
    except requests.RequestException as e:
        print(f"⚠️ Erreur warmup sur {path} ({params}): {e}")

    for _ in range(iterations):
        try:
            t0 = time.perf_counter()
            resp = requests.get(f"{BASE_URL}{path}", params=params, headers=HEADERS, timeout=10)
            client_ms = (time.perf_counter() - t0) * 1000

            if resp.status_code == 200:
                body = resp.json()
                latencies.append(body.get("elapsed_ms", client_ms))
                last_count = body.get("count", 0)
            else:
                errors += 1
        except requests.RequestException:
            errors += 1

    if errors:
        print(f"⚠️ {errors}/{iterations} requêtes échouées sur {path}")

    return {
        "p50": round(percentile(latencies, 50), 2),
        "p95": round(percentile(latencies, 95), 2),
        "avg": round(statistics.mean(latencies), 2) if latencies else 0.0,
        "count": last_count,
    }

def generate_chart(results, has_es):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib non installé : graphique ignoré.")
        return

    labels = [r["name"] for r in results]
    mongo_p95 = [r["mongo"]["p95"] for r in results]
    x = range(len(labels))

    fig, ax = plt.subplots(figsize=(10, 5))
    width = 0.35

    if has_es:
        es_p95 = [r["es"]["p95"] for r in results]
        ax.bar([i - width / 2 for i in x], mongo_p95, width, label="MongoDB (P95 ms)", color="#4DB33D")
        ax.bar([i + width / 2 for i in x], es_p95, width, label="Elasticsearch (P95 ms)", color="#005571")
    else:
        ax.bar(x, mongo_p95, width, label="MongoDB (P95 ms)", color="#4DB33D")

    ax.set_ylabel("Latence P95 (ms)")
    ax.set_title("Benchmark Latence P95 : MongoDB vs Elasticsearch (50 000 annonces)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.5)

    plt.tight_layout()
    plt.savefig("benchmark_results.png", dpi=150)
    print("\nGraphique sauvegardé dans : benchmark_results.png")


def main():
    has_mongo = check_endpoint("/api/search/mongo")
    has_es = check_endpoint("/api/search/es")

    if not has_mongo:
        print("/api/search/mongo inaccessible. Lancez : uvicorn backend.main:app --reload")
        return

    if not has_es:
        print("/api/search/es pas encore disponible (en attente de la partie d'Ishak).")
        print("   → Exécution en mode MongoDB uniquement.\n")

    results = []
    header = f"{'Scénario':<35} | {'Mongo P50':>9} | {'Mongo P95':>9} | {'Hits':>4}"
    if has_es:
        header += f" || {'ES P50':>8} | {'ES P95':>8} | {'Hits':>4}"
    print(header)
    print("-" * len(header))

    for sc in SCENARIOS:
        m_res = run_engine_benchmark("/api/search/mongo", sc["params"], ITERATIONS)
        entry = {"name": sc["name"], "mongo": m_res}

        line = f"{sc['name']:<35} | {m_res['p50']:>7}ms | {m_res['p95']:>7}ms | {m_res['count']:>4}"
        if has_es:
            e_res = run_engine_benchmark("/api/search/es", sc["params"], ITERATIONS)
            entry["es"] = e_res
            line += f" || {e_res['p50']:>6}ms | {e_res['p95']:>6}ms | {e_res['count']:>4}"

        results.append(entry)
        print(line)

    generate_chart(results, has_es)


if __name__ == "__main__":
    main()