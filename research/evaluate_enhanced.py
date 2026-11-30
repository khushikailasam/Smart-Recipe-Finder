import csv
import sqlite3
import time
import statistics

from pathlib import Path

import optimized_baseline as m0
import enhanced_ranker as m1
import enhanced_ranker_v2 as m2
import enhanced_ranker_v3 as m3

from baseline import prepare_query


ROOT = Path(__file__).resolve().parent.parent

DB_FILE = ROOT / "data" / "recipes.db"

QUERY_FILE = (
    ROOT / "results" / "baseline_evaluation.csv"
)

OUTPUT_FILE = (
    ROOT / "results" / "enhanced_comparison.csv"
)

SUMMARY_FILE = (
    ROOT / "results" / "enhanced_summary.csv"
)

TOP_K = 5
REPEATS = 3


MODELS = {
    "M0_Optimized_Baseline": m0.recommend_recipes,
    "M1_Enhanced_V1": m1.recommend_recipes,
    "M2_Enhanced_V2": m2.recommend_recipes,
    "M3_Enhanced_V3": m3.recommend_recipes
}


def load_queries():

    queries = []

    with open(
        QUERY_FILE,
        encoding="utf-8-sig"
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            ingredients = [
                item.strip()
                for item in row["ingredients"].split(",")
                if item.strip()
            ]

            queries.append({
                "query_id": row["query_id"],
                "ingredients": ingredients
            })

    return queries


def common_metrics(
    connection,
    ingredients,
    recommendations
):

    query = prepare_query(ingredients)

    metrics = []

    for recipe in recommendations:

        rows = connection.execute("""
            SELECT raw_ingredient,
                   normalized_ingredient
            FROM recipe_ingredients
            WHERE recipe_id = ?
        """, (
            recipe["recipe_id"],
        )).fetchall()

        required = {
            row[1]
            for row in rows
            if row[1]
        }

        unknown = sum(
            1 for row in rows
            if not row[1]
        )

        matched = query & required

        requirement_count = (
            len(required) + unknown
        )

        union_count = (
            len(query | required) + unknown
        )

        qmr = (
            len(matched) / len(query)
            if query else 0
        )

        coverage = (
            len(matched) / requirement_count
            if requirement_count else 0
        )

        jaccard = (
            len(matched) / union_count
            if union_count else 0
        )

        balance = (
            2 * qmr * coverage
            / (qmr + coverage)
            if qmr + coverage else 0
        )

        missing = (
            len(required - query) + unknown
        )

        metrics.append({
            "query_match_ratio": qmr * 100,
            "recipe_coverage": coverage * 100,
            "jaccard_similarity": jaccard,
            "balanced_score": balance * 100,
            "complete_query_match": (
                100 if qmr == 1 else 0
            ),
            "complete_recipe_coverage": (
                100 if coverage == 1 else 0
            ),
            "missing_ingredients": missing
        })

    fields = [
        "query_match_ratio",
        "recipe_coverage",
        "jaccard_similarity",
        "balanced_score",
        "complete_query_match",
        "complete_recipe_coverage",
        "missing_ingredients"
    ]

    return {
        field: (
            statistics.mean(
                row[field] for row in metrics
            )
            if metrics else (
                None if field == "missing_ingredients"
                else 0
            )
        )
        for field in fields
    }


def enhanced_metrics(recommendations):

    if not recommendations:

        return {
            "detected_essential_coverage": None,
            "essential_detection_rate": None,
            "complete_detected_essential_rate": None,
            "potential_coverage": None,
            "weighted_coverage": None,
            "average_substitutions": None
        }

    if "essential_count" not in recommendations[0]:

        return {
            "detected_essential_coverage": None,
            "essential_detection_rate": None,
            "complete_detected_essential_rate": None,
            "potential_coverage": None,
            "weighted_coverage": None,
            "average_substitutions": None
        }

    known = [
        row for row in recommendations
        if row["essential_count"] > 0
    ]

    return {
        "detected_essential_coverage": (
            statistics.mean(
                row["essential_coverage"]
                for row in known
            ) * 100
            if known else None
        ),

        "essential_detection_rate": (
            len(known)
            / len(recommendations)
            * 100
        ),

        "complete_detected_essential_rate": (
            sum(
                row["essential_count"] > 0
                and not row["missing_essential"]
                for row in recommendations
            )
            / len(recommendations)
            * 100
        ),

        "potential_coverage": (
            statistics.mean(
                row["potential_coverage"]
                for row in recommendations
            ) * 100
        ),

        "weighted_coverage": (
            statistics.mean(
                row["weighted_coverage"]
                for row in recommendations
            ) * 100
        ),

        "average_substitutions": (
            statistics.mean(
                sum(
                    item["category"] != "optional"
                    for item in row["substitutions"]
                )
                for row in recommendations
            )
        )
    }


def save_csv(path, rows):

    if not rows:
        return

    with open(
        path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()
        writer.writerows(rows)


def evaluate():

    queries = load_queries()

    results = []

    model_names = list(MODELS)

    connection = sqlite3.connect(DB_FILE)

    print("=" * 70)
    print("COMPARATIVE RECOMMENDATION EVALUATION")
    print("=" * 70)

    print("Models:", len(MODELS))
    print("Queries:", len(queries))
    print("Top K:", TOP_K)
    print("Repeats:", REPEATS)

    print(
        "Total recommendation runs:",
        len(MODELS) * len(queries) * REPEATS
    )

    try:

        for query_index, query in enumerate(queries):

            ingredients = query["ingredients"]

            print("\n" + "=" * 70)

            print(
                f"QUERY {query_index + 1}/{len(queries)}"
            )

            print(
                "Ingredients:",
                ", ".join(ingredients)
            )

            timings = {
                name: []
                for name in model_names
            }

            recommendations = {}

            for repeat in range(REPEATS):

                offset = (
                    query_index + repeat
                ) % len(model_names)

                order = (
                    model_names[offset:]
                    + model_names[:offset]
                )

                for name in order:

                    function = MODELS[name]

                    start = time.perf_counter()

                    current = function(
                        ingredients,
                        top_k=TOP_K
                    )

                    elapsed = (
                        time.perf_counter() - start
                    ) * 1000

                    timings[name].append(elapsed)

                    if name not in recommendations:

                        recommendations[name] = current

                    else:

                        previous_ids = [
                            r["recipe_id"]
                            for r in recommendations[name]
                        ]

                        current_ids = [
                            r["recipe_id"]
                            for r in current
                        ]

                        if previous_ids != current_ids:

                            print(
                                "WARNING: Inconsistent ranking:",
                                name
                            )

            for name in model_names:

                recommended = recommendations[name]

                common = common_metrics(
                    connection,
                    ingredients,
                    recommended
                )

                enhanced = enhanced_metrics(
                    recommended
                )

                row = {
                    "query_id": query["query_id"],
                    "model": name,
                    "ingredients": ", ".join(ingredients),
                    "recommendations": len(recommended),
                    **common,
                    **enhanced,
                    "response_time_ms": (
                        statistics.median(timings[name])
                    ),
                    "trial_times_ms": ";".join(
                        f"{value:.2f}"
                        for value in timings[name]
                    ),
                    "top_recipe": (
                        recommended[0]["title"]
                        if recommended else ""
                    ),
                    "recipe_ids": ";".join(
                        str(item["recipe_id"])
                        for item in recommended
                    )
                }

                results.append(row)

                print("\nModel:", name)

                print(
                    "Top recipe:",
                    row["top_recipe"]
                )

                print(
                    f"Query match: "
                    f"{row['query_match_ratio']:.2f}%"
                )

                print(
                    f"Recipe coverage: "
                    f"{row['recipe_coverage']:.2f}%"
                )

                print(
                    f"Balanced score: "
                    f"{row['balanced_score']:.2f}%"
                )

                print(
                    f"Jaccard: "
                    f"{row['jaccard_similarity']:.4f}"
                )

                print(
                    f"Response time: "
                    f"{row['response_time_ms']:.2f} ms"
                )

            save_csv(OUTPUT_FILE, results)

    finally:

        connection.close()

    return results


def summarize(results):

    fields = [
        "recommendations",
        "query_match_ratio",
        "recipe_coverage",
        "jaccard_similarity",
        "balanced_score",
        "complete_query_match",
        "complete_recipe_coverage",
        "missing_ingredients",
        "detected_essential_coverage",
        "essential_detection_rate",
        "complete_detected_essential_rate",
        "potential_coverage",
        "weighted_coverage",
        "average_substitutions",
        "response_time_ms"
    ]

    summaries = []

    print("\n" + "=" * 70)
    print("FINAL COMPARATIVE SUMMARY")
    print("=" * 70)

    for name in MODELS:

        rows = [
            row for row in results
            if row["model"] == name
        ]

        summary = {
            "model": name,
            "total_queries": len(rows)
        }

        for field in fields:

            values = [
                row[field]
                for row in rows
                if row[field] is not None
            ]

            summary[field] = (
                statistics.mean(values)
                if values else None
            )

        summaries.append(summary)

        print("\n" + "-" * 70)
        print(name)
        print("-" * 70)

        for key, value in summary.items():

            if key == "model":
                continue

            label = key.replace("_", " ").title()

            if value is None:

                print(f"{label}: N/A")

            elif isinstance(value, (float, int)):

                print(f"{label}: {value:.4f}")

            else:

                print(f"{label}: {value}")

    save_csv(SUMMARY_FILE, summaries)

    print("\nDetailed results saved to:")
    print(OUTPUT_FILE)

    print("\nSummary saved to:")
    print(SUMMARY_FILE)


if __name__ == "__main__":

    start = time.perf_counter()

    results = evaluate()

    summarize(results)

    elapsed = time.perf_counter() - start

    print(
        f"\nTotal evaluation time: "
        f"{elapsed:.2f} seconds"
    )

    print("\nComparative evaluation completed.")