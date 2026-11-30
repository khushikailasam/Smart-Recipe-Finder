import time
import cProfile
import pstats
import io
import statistics

from pathlib import Path
from hybrid_engine import HybridEngine

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"

RESULTS_DIR.mkdir(exist_ok=True)

print("=" * 60)
print("HYBRID ENGINE PERFORMANCE PROFILING")
print("=" * 60)

engine = HybridEngine()

queries = [
    ["tomato", "onion", "garlic", "salt", "olive oil"],
    ["chicken", "butter", "garlic", "onion"],
    ["egg", "milk", "sugar", "all-purpose flour"],
    ["rice", "carrot", "onion", "garlic"],
    ["pasta", "tomato", "cheese", "olive oil"]
]

timing_results = []

for query_id, query in enumerate(queries, 1):

    print("\n" + "=" * 60)
    print("QUERY", query_id)
    print("Ingredients:", ", ".join(query))
    print("=" * 60)

    start = time.perf_counter()

    candidates, canonical, stats = (
        engine.retrieve_candidates(query)
    )

    retrieval_time = (
        time.perf_counter() - start
    ) * 1000

    start = time.perf_counter()

    recipes = engine.semantic.fetch_recipes(
        candidates
    )

    database_time = (
        time.perf_counter() - start
    ) * 1000

    start = time.perf_counter()

    scored = []

    for recipe in recipes:

        result = engine.calculate_score(
            recipe,
            canonical
        )

        result["recipe_id"] = recipe["recipe_id"]

        scored.append(result)

    scoring_time = (
        time.perf_counter() - start
    ) * 1000

    start = time.perf_counter()

    scored.sort(
        key=lambda item: (
            -item["hybrid_score"],
            -item["exact_coverage"],
            -item["query_match_ratio"],
            item["recipe_id"]
        )
    )

    top_results = scored[:5]

    sorting_time = (
        time.perf_counter() - start
    ) * 1000

    total = (
        retrieval_time
        + database_time
        + scoring_time
        + sorting_time
    )

    row = {
        "retrieval": retrieval_time,
        "database": database_time,
        "scoring": scoring_time,
        "sorting": sorting_time,
        "total": total
    }

    timing_results.append(row)

    print("Candidates:", len(candidates))

    for name, value in row.items():

        print(
            f"{name.title():20s}: {value:.2f} ms"
        )

    print(
        "Top recipe IDs:",
        [r["recipe_id"] for r in top_results]
    )

print("\n" + "=" * 60)
print("AVERAGE COMPONENT EXECUTION TIMES")
print("=" * 60)

averages = {}

for key in timing_results[0]:

    averages[key] = statistics.mean(
        row[key] for row in timing_results
    )

    print(
        f"{key.title():20s}: "
        f"{averages[key]:.2f} ms"
    )

print("\nComponent contribution:")

for key in ["retrieval", "database", "scoring", "sorting"]:

    percentage = (
        averages[key] / averages["total"] * 100
    )

    print(
        f"{key.title():20s}: "
        f"{percentage:.2f}%"
    )

print("\n" + "=" * 60)
print("REPEATED RESPONSE TIME TEST")
print("=" * 60)

for query_id, query in enumerate(queries, 1):

    trials = []

    for _ in range(3):

        start = time.perf_counter()

        results, stats = engine.recommend(
            query,
            top_k=5
        )

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        trials.append(elapsed)

    print(
        f"Query {query_id}: "
        f"Median = {statistics.median(trials):.2f} ms | "
        f"Trials = {[round(t, 2) for t in trials]}"
    )

print("\n" + "=" * 60)
print("DETAILED FUNCTION PROFILING")
print("=" * 60)

profiler = cProfile.Profile()

profiler.enable()

engine.recommend(
    queries[0],
    top_k=5
)

profiler.disable()

stream = io.StringIO()

profile_stats = pstats.Stats(
    profiler,
    stream=stream
)

profile_stats.strip_dirs()

profile_stats.sort_stats("cumulative")

profile_stats.print_stats(25)

report = stream.getvalue()

print(report)

output_file = RESULTS_DIR / "hybrid_profile.txt"

output_file.write_text(
    report,
    encoding="utf-8"
)

print("Profile saved to:", output_file)

print("\nHybrid performance profiling completed.")