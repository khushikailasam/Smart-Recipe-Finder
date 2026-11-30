import csv
import time
from pathlib import Path
from statistics import mean, median

from baseline import recommend_recipes as original
from optimized_baseline import recommend_recipes as optimized

RESULTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "results"
)

BASELINE_FILE = RESULTS_DIR / "baseline_evaluation.csv"

OUTPUT_FILE = RESULTS_DIR / "optimized_evaluation.csv"

REPEATS = 3

with open(
    BASELINE_FILE,
    "r",
    encoding="utf-8",
    newline=""
) as file:

    queries = list(csv.DictReader(file))


def measure(function, ingredients):

    start = time.perf_counter()

    results = function(
        ingredients,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return results, elapsed


def compare_results(first, second):

    if len(first) != len(second):
        return False

    for a, b in zip(first, second):

        if a["recipe_id"] != b["recipe_id"]:
            return False

        if a["matched"] != b["matched"]:
            return False

        if a["missing"] != b["missing"]:
            return False

        if a["unrecognized"] != b["unrecognized"]:
            return False

        for metric in [
            "query_match_ratio",
            "recipe_coverage",
            "jaccard"
        ]:

            if abs(a[metric] - b[metric]) > 1e-10:
                return False

    return True


evaluation = []

print("=" * 60)
print("OPTIMIZED BASELINE EVALUATION")
print("=" * 60)

print("Total queries:", len(queries))
print("Repeated measurements:", REPEATS)

for query in queries:

    query_id = int(query["query_id"])

    ingredients = [
        item.strip()
        for item in query["ingredients"].split(",")
        if item.strip()
    ]

    original_times = []
    optimized_times = []

    identical = True

    for repeat in range(REPEATS):

        if (query_id + repeat) % 2 == 0:

            old_results, old_time = measure(
                original, ingredients
            )

            new_results, new_time = measure(
                optimized, ingredients
            )

        else:

            new_results, new_time = measure(
                optimized, ingredients
            )

            old_results, old_time = measure(
                original, ingredients
            )

        original_times.append(old_time)
        optimized_times.append(new_time)

        identical = (
            identical
            and compare_results(
                old_results,
                new_results
            )
        )

    original_ms = median(original_times)
    optimized_ms = median(optimized_times)

    speedup = original_ms / optimized_ms

    reduction = (
        1 - optimized_ms / original_ms
    ) * 100

    query_match = mean(
        r["query_match_ratio"]
        for r in new_results
    ) * 100 if new_results else 0

    coverage = mean(
        r["recipe_coverage"]
        for r in new_results
    ) * 100 if new_results else 0

    jaccard = mean(
        r["jaccard"]
        for r in new_results
    ) if new_results else 0

    evaluation.append({
        "query_id": query_id,
        "ingredients": ", ".join(ingredients),
        "recommendations": len(new_results),
        "identical_results": identical,
        "query_match_ratio": query_match,
        "recipe_coverage": coverage,
        "jaccard_similarity": jaccard,
        "original_response_ms": original_ms,
        "optimized_response_ms": optimized_ms,
        "speedup": speedup,
        "reduction_percent": reduction,
        "original_trials_ms": ";".join(
            str(t) for t in original_times
        ),
        "optimized_trials_ms": ";".join(
            str(t) for t in optimized_times
        )
    })

    print("\n" + "-" * 60)

    print(f"QUERY {query_id}/{len(queries)}")

    print("Ingredients:", ", ".join(ingredients))

    print("Identical results:", identical)

    print(f"Query match: {query_match:.2f}%")
    print(f"Recipe coverage: {coverage:.2f}%")

    print(f"Original: {original_ms:.2f} ms")
    print(f"Optimized: {optimized_ms:.2f} ms")

    print(f"Speedup: {speedup:.2f}x")
    print(f"Reduction: {reduction:.2f}%")


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=list(evaluation[0].keys())
    )

    writer.writeheader()
    writer.writerows(evaluation)


average_original = mean(
    row["original_response_ms"]
    for row in evaluation
)

average_optimized = mean(
    row["optimized_response_ms"]
    for row in evaluation
)

identical_count = sum(
    row["identical_results"]
    for row in evaluation
)

overall_speedup = (
    average_original / average_optimized
)

overall_reduction = (
    1 - average_optimized / average_original
) * 100

print("\n" + "=" * 60)
print("FINAL OPTIMIZATION EVALUATION")
print("=" * 60)

print("Total queries:", len(evaluation))

print("Identical results:", identical_count)

print(
    f"Result consistency: "
    f"{identical_count / len(evaluation) * 100:.2f}%"
)

print(
    f"Average query match ratio: "
    f"{mean(r['query_match_ratio'] for r in evaluation):.2f}%"
)

print(
    f"Average recipe coverage: "
    f"{mean(r['recipe_coverage'] for r in evaluation):.2f}%"
)

print(
    f"Average Jaccard similarity: "
    f"{mean(r['jaccard_similarity'] for r in evaluation):.4f}"
)

print(
    f"Average original response time: "
    f"{average_original:.2f} ms"
)

print(
    f"Average optimized response time: "
    f"{average_optimized:.2f} ms"
)

print(
    f"Overall speedup: "
    f"{overall_speedup:.2f}x"
)

print(
    f"Overall response time reduction: "
    f"{overall_reduction:.2f}%"
)

print(
    f"Fastest optimized query: "
    f"{min(r['optimized_response_ms'] for r in evaluation):.2f} ms"
)

print(
    f"Slowest optimized query: "
    f"{max(r['optimized_response_ms'] for r in evaluation):.2f} ms"
)

print("\nResults saved to:", OUTPUT_FILE)

print("\nOptimization evaluation completed.")