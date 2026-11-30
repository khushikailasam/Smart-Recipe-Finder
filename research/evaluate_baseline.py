import csv
import time
from pathlib import Path
from statistics import mean
from baseline import recommend_recipes

RESULTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "results"
)

RESULTS_DIR.mkdir(exist_ok=True)

OUTPUT_FILE = RESULTS_DIR / "baseline_evaluation.csv"

QUERIES = [
    ["tomato", "onion", "garlic", "salt", "olive oil"],
    ["chicken", "butter", "garlic", "onion"],
    ["egg", "milk", "sugar", "all-purpose flour"],
    ["rice", "carrot", "onion", "garlic"],
    ["pasta", "tomato", "cheese", "olive oil"],
    ["potato", "salt", "butter"],
    ["banana", "milk", "sugar"],
    ["bread", "egg", "milk", "butter"],
    ["mushroom", "garlic", "butter", "onion"],
    ["spinach", "garlic", "olive oil"],
    ["chickpeas", "lemon juice", "garlic", "olive oil"],
    ["carrot", "potato", "onion", "salt"],
    ["apple", "sugar", "ground cinnamon"],
    ["chicken breast", "lemon juice", "garlic", "salt"],
    ["egg", "cheese", "onion", "butter"],
    ["rice", "egg", "soy sauce", "green onion"],
    ["tomato", "cucumber", "onion", "lemon juice"],
    ["all-purpose flour", "butter", "sugar", "egg"],
    ["milk", "heavy cream", "sugar", "vanilla extract"],
    ["broccoli", "garlic", "salt", "olive oil"]
]

evaluation = []

print("=" * 60)
print("AUTOMATED BASELINE EVALUATION")
print("=" * 60)

print("Total test queries:", len(QUERIES))

for query_id, ingredients in enumerate(
    QUERIES, start=1
):

    print("\n" + "-" * 60)
    print(f"QUERY {query_id}/{len(QUERIES)}")
    print("Ingredients:", ", ".join(ingredients))

    start = time.perf_counter()

    results = recommend_recipes(
        ingredients,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    if results:

        query_match = mean(
            r["query_match_ratio"]
            for r in results
        ) * 100

        coverage = mean(
            r["recipe_coverage"]
            for r in results
        ) * 100

        jaccard = mean(
            r["jaccard"]
            for r in results
        )

        complete_query_match = (
            sum(
                r["query_match_ratio"] == 1
                for r in results
            ) / len(results) * 100
        )

        complete_recipe_coverage = (
            sum(
                r["recipe_coverage"] == 1
                for r in results
            ) / len(results) * 100
        )

        average_missing = mean(
            len(r["missing"])
            + len(r["unrecognized"])
            for r in results
        )

        top_recipe = results[0]["title"]

    else:

        query_match = 0
        coverage = 0
        jaccard = 0
        complete_query_match = 0
        complete_recipe_coverage = 0
        average_missing = None
        top_recipe = "No recommendation"

    row = {
        "query_id": query_id,
        "ingredients": ", ".join(ingredients),
        "recommendations": len(results),
        "query_match_ratio": query_match,
        "recipe_coverage": coverage,
        "jaccard_similarity": jaccard,
        "complete_query_match": complete_query_match,
        "complete_recipe_coverage": complete_recipe_coverage,
        "average_missing_ingredients": average_missing,
        "response_time_ms": elapsed,
        "top_recipe": top_recipe
    }

    evaluation.append(row)

    print("Top recipe:", top_recipe)
    print(f"Query match: {query_match:.2f}%")
    print(f"Recipe coverage: {coverage:.2f}%")
    print(f"Jaccard similarity: {jaccard:.4f}")
    print(f"Response time: {elapsed:.2f} ms")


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


print("\n" + "=" * 60)
print("FINAL BASELINE EVALUATION RESULTS")
print("=" * 60)

print("Total queries:", len(evaluation))

successful = sum(
    row["recommendations"] > 0
    for row in evaluation
)

print("Successful queries:", successful)

print(
    f"Query success rate: "
    f"{successful / len(evaluation) * 100:.2f}%"
)

metrics = {
    "query_match_ratio": "Average query match ratio",
    "recipe_coverage": "Average recipe coverage",
    "jaccard_similarity": "Average Jaccard similarity",
    "complete_query_match": "Complete query match rate",
    "complete_recipe_coverage": "Complete recipe coverage rate",
    "average_missing_ingredients": "Average missing ingredients",
    "response_time_ms": "Average response time (ms)"
}

for key, label in metrics.items():

    values = [
        row[key]
        for row in evaluation
        if row[key] is not None
    ]

    if values:
        value = mean(values)
        print(f"{label}: {value:.4f}")
    else:
        print(f"{label}: Not available")

print(
    "Total recommendations:",
    sum(
        row["recommendations"]
        for row in evaluation
    )
)

print("\nResults saved to:", OUTPUT_FILE)

print("\nBaseline evaluation completed successfully.")