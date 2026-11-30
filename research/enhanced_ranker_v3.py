import sqlite3
import json
import time

import enhanced_ranker_v2 as v2
import enhanced_ranker as v1


DB_FILE = v2.DB_FILE

CANDIDATE_LIMIT = 1500


def balanced_score(query_match, coverage):

    if query_match + coverage == 0:
        return 0.0

    return (
        2 * query_match * coverage
        / (query_match + coverage)
    )


def retrieve_candidates(connection, query):

    expanded = v1.expand_query(query)

    if not expanded:
        return []

    placeholders = ",".join(
        "?" for _ in expanded
    )

    sql = f"""
        WITH matches AS (
            SELECT recipe_id,
                   COUNT(
                       DISTINCT canonical_ingredient
                   ) AS match_count

            FROM refined_ingredients

            WHERE canonical_ingredient
            IN ({placeholders})

            GROUP BY recipe_id
        )

        SELECT m.recipe_id,
               m.match_count,

               2.0 * m.match_count
               / (
                   ? + s.requirement_count
               ) AS candidate_score

        FROM matches m

        JOIN refined_statistics s
        ON m.recipe_id = s.recipe_id

        ORDER BY candidate_score DESC,
                 m.match_count DESC,
                 m.recipe_id ASC

        LIMIT ?
    """

    parameters = (
        tuple(sorted(expanded))
        + (len(expanded), CANDIDATE_LIMIT)
    )

    return connection.execute(
        sql,
        parameters
    ).fetchall()


def score_recipe(title, ingredients, query):

    result = v2.score_recipe(
        title,
        ingredients,
        query
    )

    q = result["query_match_ratio"]
    c = result["exact_coverage"]
    w = result["weighted_coverage"]
    e = result["essential_coverage"]

    balance = balanced_score(q, c)

    if result["essential_count"] > 0:

        penalty = 1 - 0.75 * (1 - e)

        score = (
            0.70 * balance
            + 0.20 * w
            + 0.10 * e
        )

    else:

        penalty = 0.90

        score = (
            0.75 * balance
            + 0.25 * w
        )

    result["balanced_score"] = balance

    result["score"] = score * penalty

    return result


def recommend_recipes(ingredients, top_k=5):

    query = v2.prepare_query(ingredients)

    if not query or top_k <= 0:
        return []

    connection = sqlite3.connect(DB_FILE)

    connection.row_factory = sqlite3.Row

    try:

        candidates = retrieve_candidates(
            connection,
            query
        )

        results = []

        for candidate in candidates:

            recipe = connection.execute("""
                SELECT recipe_id,
                       title,
                       source,
                       ingredients,
                       calories

                FROM recipes

                WHERE recipe_id = ?
            """, (
                candidate["recipe_id"],
            )).fetchone()

            if recipe is None:
                continue

            ingredient_list = json.loads(
                recipe["ingredients"]
            )

            result = score_recipe(
                recipe["title"],
                ingredient_list,
                query
            )

            result.update({
                "recipe_id": recipe["recipe_id"],
                "title": recipe["title"],
                "source": recipe["source"],
                "calories": recipe["calories"]
            })

            results.append(result)

        results.sort(
            key=lambda item: (
                -item["score"],
                -item["balanced_score"],
                -item["exact_coverage"],
                item["recipe_id"]
            )
        )

        return results[:top_k]

    finally:

        connection.close()


def display_summary(results, elapsed):

    print("\n" + "=" * 60)
    print("ENHANCED V3 SUMMARY")
    print("=" * 60)

    print("Recommendations:", len(results))

    if not results:
        return

    metrics = [
        "query_match_ratio",
        "exact_coverage",
        "potential_coverage",
        "weighted_coverage",
        "balanced_score"
    ]

    for metric in metrics:

        average = (
            sum(r[metric] for r in results)
            / len(results)
        )

        print(
            metric.replace("_", " ").title(),
            f": {average * 100:.2f}%"
        )

    known = [
        r for r in results
        if r["essential_count"] > 0
    ]

    if known:

        essential_average = (
            sum(
                r["essential_coverage"]
                for r in known
            ) / len(known)
        )

        print(
            f"Detected essential coverage: "
            f"{essential_average * 100:.2f}%"
        )

    else:

        print("Detected essential coverage: N/A")

    print(
        "Uncertain essential classifications:",
        len(results) - len(known)
    )

    print(
        "Recipes with all detected essential ingredients:",
        sum(
            r["essential_count"] > 0
            and not r["missing_essential"]
            for r in results
        )
    )

    print(
        "Complete exact recipe coverage:",
        sum(
            r["exact_coverage"] == 1.0
            for r in results
        )
    )

    print(
        "Average missing ingredients without alternatives:",
        round(
            sum(
                len(r["missing"])
                for r in results
            ) / len(results),
            2
        )
    )

    print(
        "Average required substitutions:",
        round(
            sum(
                sum(
                    s["category"] != "optional"
                    for s in r["substitutions"]
                )
                for r in results
            ) / len(results),
            2
        )
    )

    print(f"Response time: {elapsed:.2f} ms")


if __name__ == "__main__":

    print("=" * 60)
    print("ENHANCED RECOMMENDATION V3")
    print("=" * 60)

    print("\nUsing existing refined ingredient index.")

    user_input = input(
        "\nEnter available ingredients: "
    )

    ingredients = [
        item.strip()
        for item in user_input.split(",")
        if item.strip()
    ]

    print(
        "\nCanonical query:",
        ", ".join(
            sorted(v2.prepare_query(ingredients))
        )
    )

    start = time.perf_counter()

    results = recommend_recipes(
        ingredients,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    v1.display_results(results)

    display_summary(results, elapsed)

    print("\nEnhanced V3 recommendation completed.")