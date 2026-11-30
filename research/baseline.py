import sqlite3
import time
from pathlib import Path
from ingredient_normalizer import normalize_ingredient

DB_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "recipes.db"
)


def prepare_query(ingredients):

    normalized = set()

    for ingredient in ingredients:

        value = normalize_ingredient(ingredient)

        if value:
            normalized.add(value)

    return normalized


def recommend_recipes(ingredients, top_k=5):

    query = prepare_query(ingredients)

    if not query:
        return []

    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()

    placeholders = ",".join("?" for _ in query)

    sql = f"""
        WITH candidates AS (
            SELECT recipe_id
            FROM recipe_ingredients
            WHERE normalized_ingredient
                IN ({placeholders})
            GROUP BY recipe_id
        )

        SELECT
            r.recipe_id,
            r.title,
            r.source,
            r.calories,
            ri.normalized_ingredient,
            ri.raw_ingredient

        FROM candidates c

        JOIN recipes r
            ON r.recipe_id = c.recipe_id

        JOIN recipe_ingredients ri
            ON ri.recipe_id = r.recipe_id

        ORDER BY r.recipe_id
    """

    cursor.execute(sql, tuple(sorted(query)))

    candidates = {}

    for row in cursor:

        recipe_id = row["recipe_id"]

        if recipe_id not in candidates:

            candidates[recipe_id] = {
                "recipe_id": recipe_id,
                "title": row["title"],
                "source": row["source"],
                "calories": row["calories"],
                "ingredients": set(),
                "unrecognized": []
            }

        ingredient = row["normalized_ingredient"]

        if ingredient:

            candidates[recipe_id][
                "ingredients"
            ].add(ingredient)

        else:

            candidates[recipe_id][
                "unrecognized"
            ].append(row["raw_ingredient"])

    connection.close()

    results = []

    for recipe in candidates.values():

        required = recipe["ingredients"]

        if not required:
            continue

        matched = query & required

        missing = required - query

        match_count = len(matched)

        query_match_ratio = (
            match_count / len(query)
        )

        requirement_count = (
            len(required)
            + len(recipe["unrecognized"])
        )

        recipe_coverage = (
            match_count / requirement_count
        )

        union_count = (
            len(query | required)
            + len(recipe["unrecognized"])
        )

        jaccard = match_count / union_count

        results.append({
            "recipe_id": recipe["recipe_id"],
            "title": recipe["title"],
            "source": recipe["source"],
            "calories": recipe["calories"],
            "matched": sorted(matched),
            "missing": sorted(missing),
            "unrecognized": recipe["unrecognized"],
            "match_count": match_count,
            "ingredient_count": requirement_count,
            "query_match_ratio": query_match_ratio,
            "recipe_coverage": recipe_coverage,
            "jaccard": jaccard
        })

    results.sort(
        key=lambda recipe: (
            -recipe["jaccard"],
            -recipe["recipe_coverage"],
            -recipe["query_match_ratio"],
            recipe["recipe_id"]
        )
    )

    return results[:top_k]


def display_results(results):

    if not results:

        print("\nNo matching recipes found.")
        return

    for rank, recipe in enumerate(
        results, start=1
    ):

        print("\n" + "=" * 60)

        print(f"RANK {rank}: {recipe['title']}")

        print("Recipe ID:", recipe["recipe_id"])

        print("Source:", recipe["source"])

        print(
            "Matched ingredients:",
            ", ".join(recipe["matched"])
        )

        print(
            "Missing ingredients:",
            ", ".join(recipe["missing"]) or "None"
        )

        if recipe["unrecognized"]:

            print(
                "Unrecognized ingredients:",
                ", ".join(recipe["unrecognized"])
            )

        print(
            "Ingredient match:",
            f"{recipe['match_count']}/"
            f"{recipe['ingredient_count']}"
        )

        print(
            f"Query match ratio: "
            f"{recipe['query_match_ratio'] * 100:.2f}%"
        )

        print(
            f"Recipe coverage: "
            f"{recipe['recipe_coverage'] * 100:.2f}%"
        )

        print(
            f"Jaccard similarity: "
            f"{recipe['jaccard']:.4f}"
        )

        print(
            "Calories:",
            recipe["calories"]
            if recipe["calories"] is not None
            else "Not available"
        )


if __name__ == "__main__":

    print("=" * 60)
    print("SMART RECIPE FINDER - BASELINE")
    print("=" * 60)

    user_input = input(
        "\nEnter available ingredients "
        "(comma separated): "
    )

    ingredients = [
        item.strip()
        for item in user_input.split(",")
        if item.strip()
    ]

    normalized = prepare_query(ingredients)

    print(
        "\nNormalized query:",
        ", ".join(sorted(normalized))
    )

    start = time.perf_counter()

    results = recommend_recipes(
        ingredients,
        top_k=5
    )

    elapsed = time.perf_counter() - start

    display_results(results)

    print("\n" + "=" * 60)
    print("SEARCH SUMMARY")
    print("=" * 60)

    print("Recommendations:", len(results))

    if results:

        avg_query_match = sum(
            r["query_match_ratio"]
            for r in results
        ) / len(results)

        avg_coverage = sum(
            r["recipe_coverage"]
            for r in results
        ) / len(results)

        avg_jaccard = sum(
            r["jaccard"]
            for r in results
        ) / len(results)

        print(
            f"Average query match ratio: "
            f"{avg_query_match * 100:.2f}%"
        )

        print(
            f"Average recipe coverage: "
            f"{avg_coverage * 100:.2f}%"
        )

        print(
            f"Average Jaccard similarity: "
            f"{avg_jaccard:.4f}"
        )

    print(
        f"Response time: "
        f"{elapsed * 1000:.2f} ms"
    )