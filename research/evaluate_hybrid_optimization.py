import csv
import time
import statistics

from pathlib import Path

from hybrid_engine import HybridEngine
from optimized_hybrid import OptimizedHybridEngine


ROOT = Path(__file__).resolve().parent.parent

RESULTS = ROOT / "results"

RESULTS.mkdir(exist_ok=True)

print("=" * 60)
print("HYBRID OPTIMIZATION EVALUATION")
print("=" * 60)

original = HybridEngine()

optimized = OptimizedHybridEngine()

queries = []

with open(
    RESULTS / "baseline_evaluation.csv",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:

        queries.append([
            ingredient.strip()
            for ingredient in row["ingredients"].split(",")
            if ingredient.strip()
        ])


def timed_recommend(engine, query):

    start = time.perf_counter()

    results, _ = engine.recommend(
        query,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return results, elapsed


rows = []

for query_id, query in enumerate(queries, 1):

    original_times = []
    optimized_times = []

    consistent = True

    for trial in range(3):

        if (query_id + trial) % 2 == 0:

            a, ta = timed_recommend(
                original,
                query
            )

            b, tb = timed_recommend(
                optimized,
                query
            )

        else:

            b, tb = timed_recommend(
                optimized,
                query
            )

            a, ta = timed_recommend(
                original,
                query
            )

        original_times.append(ta)

        optimized_times.append(tb)

        if a != b:

            consistent = False

    original_median = statistics.median(
        original_times
    )

    optimized_median = statistics.median(
        optimized_times
    )

    speedup = (
        original_median / optimized_median
    )

    reduction = (
        1 - optimized_median / original_median
    ) * 100

    row = {
        "query_id": query_id,
        "ingredients": ", ".join(query),
        "identical_results": consistent,
        "original_ms": original_median,
        "optimized_ms": optimized_median,
        "speedup": speedup,
        "reduction_percent": reduction,
        "original_first_trial_ms": original_times[0],
        "optimized_first_trial_ms": optimized_times[0]
    }

    rows.append(row)

    print("\nQuery", query_id)
    print("Ingredients:", ", ".join(query))
    print("Identical results:", consistent)

    print(
        "Original:",
        f"{original_median:.2f} ms"
    )

    print(
        "Optimized:",
        f"{optimized_median:.2f} ms"
    )

    print("Speedup:", f"{speedup:.2f}x")


original_average = statistics.mean(
    row["original_ms"]
    for row in rows
)

optimized_average = statistics.mean(
    row["optimized_ms"]
    for row in rows
)

identical_count = sum(
    row["identical_results"]
    for row in rows
)

print("\n" + "=" * 60)
print("FINAL OPTIMIZATION RESULTS")
print("=" * 60)

print("Total queries:", len(rows))

print("Identical results:", identical_count)

print(
    "Result consistency:",
    f"{identical_count / len(rows) * 100:.2f}%"
)

print(
    "Average original response time:",
    f"{original_average:.2f} ms"
)

print(
    "Average optimized response time:",
    f"{optimized_average:.2f} ms"
)

print(
    "Overall speedup:",
    f"{original_average / optimized_average:.2f}x"
)

print(
    "Overall latency reduction:",
    f"{(1 - optimized_average / original_average) * 100:.2f}%"
)

print(
    "Average original first-trial time:",
    f"{statistics.mean(r['original_first_trial_ms'] for r in rows):.2f} ms"
)

print(
    "Average optimized first-trial time:",
    f"{statistics.mean(r['optimized_first_trial_ms'] for r in rows):.2f} ms"
)

output = RESULTS / "hybrid_optimization_evaluation.csv"

with open(
    output,
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=list(rows[0].keys())
    )

    writer.writeheader()
    writer.writerows(rows)

print("\nResults saved to:", output)

print("\nHybrid optimization evaluation completed.")