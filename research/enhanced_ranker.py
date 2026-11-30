import sqlite3
import time
import json

from pathlib import Path
from functools import lru_cache

from ingredient_matcher import canonicalize
from essential_ingredients import classify_recipe
from substitution_engine import find_substitution
from substitution_engine import SUBSTITUTIONS
from ingredient_matcher import COMPATIBLE_VARIANTS


DB_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "recipes.db"
)

CANDIDATE_LIMIT = 1000


def prepare_database():

    connection = sqlite3.connect(DB_FILE)

    try:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS enhanced_ingredients (
                ingredient_id INTEGER PRIMARY KEY,
                recipe_id INTEGER NOT NULL,
                canonical_ingredient TEXT
            )
        """)

        connection.execute(
            "DELETE FROM enhanced_ingredients"
        )

        last_id = 0
        processed = 0
        batch_size = 10000

        while True:

            rows = connection.execute("""
                SELECT ingredient_id,
                       recipe_id,
                       raw_ingredient
                FROM recipe_ingredients
                WHERE ingredient_id > ?
                ORDER BY ingredient_id
                LIMIT ?
            """, (last_id, batch_size)).fetchall()

            if not rows:
                break

            batch = [
                (
                    ingredient_id,
                    recipe_id,
                    canonicalize(raw) or None
                )
                for ingredient_id, recipe_id, raw in rows
            ]

            connection.executemany("""
                INSERT INTO enhanced_ingredients
                VALUES (?, ?, ?)
            """, batch)

            last_id = rows[-1][0]
            processed += len(rows)

            if processed % 100000 == 0:
                print("Processed:", processed)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_enhanced_lookup
            ON enhanced_ingredients(
                canonical_ingredient,
                recipe_id
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_enhanced_recipe
            ON enhanced_ingredients(recipe_id)
        """)

        connection.commit()

        print("Enhanced ingredients indexed:", processed)

    finally:

        connection.close()


def prepare_query(ingredients):

    return {
        canonicalize(item)
        for item in ingredients
        if canonicalize(item)
    }


def expand_query(query):

    expanded = set(query)

    for base, variants in COMPATIBLE_VARIANTS.items():

        family = variants | {base}

        if query & family:
            expanded.update(family)

    for required, alternatives in SUBSTITUTIONS.items():

        if query & set(alternatives):
            expanded.add(required)

    return expanded


def retrieve_candidates(connection, query):

    expanded = expand_query(query)

    if not expanded:
        return []

    placeholders = ",".join(
        "?" for _ in expanded
    )

    sql = f"""
        SELECT
            e.recipe_id,
            COUNT(
                DISTINCT e.canonical_ingredient
            ) AS match_count,

            1.0 * COUNT(
                DISTINCT e.canonical_ingredient
            ) / MAX(s.requirement_count, 1)
            AS approximate_coverage

        FROM enhanced_ingredients e

        JOIN recipe_statistics s
        ON e.recipe_id = s.recipe_id

        WHERE e.canonical_ingredient
        IN ({placeholders})

        GROUP BY e.recipe_id

        ORDER BY
            approximate_coverage DESC,
            match_count DESC,
            e.recipe_id ASC

        LIMIT ?
    """

    parameters = (
        tuple(sorted(expanded))
        + (CANDIDATE_LIMIT,)
    )

    return connection.execute(
        sql,
        parameters
    ).fetchall()


@lru_cache(maxsize=50000)
def cached_substitution(required, query):

    return find_substitution(
        required,
        query
    )


def classify_enhanced(title, ingredients):

    classified = classify_recipe(
        title,
        ingredients
    )

    title_lower = title.lower()

    for item in classified:

        canonical = item["canonical"]

        if item["category"] == "optional":
            continue

        structural = False

        if "chocolate" in title_lower:

            if canonical in {
                "cocoa powder",
                "chocolate",
                "dark chocolate",
                "unsweetened cocoa powder"
            }:
                structural = True

        if any(
            word in title_lower
            for word in [
                "cake",
                "pancake",
                "muffin",
                "cookie"
            ]
        ):

            if canonical in {
                "all-purpose flour",
                "flour",
                "egg",
                "cake flour"
            }:
                structural = True

        if structural:

            item["category"] = "essential"
            item["weight"] = 3.0
            item["reason"] = (
                "Recipe-category structural ingredient"
            )

    return classified


def score_recipe(title, ingredients, query):

    classified = classify_enhanced(
        title,
        ingredients
    )

    unique = {}

    for item in classified:

        key = item["canonical"]

        if not key:
            key = "unknown:" + item["ingredient"]

        if (
            key not in unique
            or item["weight"] > unique[key]["weight"]
        ):
            unique[key] = item

    classified = list(unique.values())

    matched = []
    missing = []
    missing_essential = []
    substitutions = []
    optional_missing = []

    total_weight = 0.0
    achieved_weight = 0.0

    essential_count = 0
    essential_matched = 0

    required_count = 0
    exact_count = 0
    potential_count = 0

    query_tuple = tuple(sorted(query))

    for item in classified:

        canonical = item["canonical"]
        category = item["category"]
        weight = item["weight"]

        if category == "essential":
            essential_count += 1

        if category != "optional":
            required_count += 1

        total_weight += weight

        result = cached_substitution(
            canonical,
            query_tuple
        )

        match_type = result["match_type"]

        if match_type == "exact":

            matched.append(canonical)

            achieved_weight += weight

            if category != "optional":
                exact_count += 1
                potential_count += 1

            if category == "essential":
                essential_matched += 1

        elif match_type in {
            "substitution",
            "compatible_variant"
        }:

            achieved_weight += (
                weight * result["score"]
            )

            if category != "optional":
                potential_count += 1

            substitutions.append({
                "required": canonical,
                "alternative": result["available"],
                "score": result["score"],
                "category": category,
                "reason": result["reason"]
            })

            if category == "essential":
                missing_essential.append(canonical)

        else:

            name = (
                canonical or item["ingredient"]
            )

            if category == "optional":

                optional_missing.append(name)

            else:

                missing.append(name)

            if category == "essential":

                missing_essential.append(name)

    query_match = (
        len(set(matched) & query) / len(query)
        if query else 0
    )

    exact_coverage = (
        exact_count / required_count
        if required_count else 0
    )

    potential_coverage = (
        potential_count / required_count
        if required_count else 0
    )

    weighted_coverage = (
        achieved_weight / total_weight
        if total_weight else 0
    )

    essential_coverage = (
        essential_matched / essential_count
        if essential_count else 0
    )

    score = (
        0.30 * query_match
        + 0.35 * weighted_coverage
        + 0.35 * essential_coverage
    )

    penalty = (
        1 - 0.5 * (1 - essential_coverage)
    )

    final_score = score * penalty

    if essential_count == 0:

        status = "Essential ingredients uncertain"

    elif missing_essential:

        status = "Essential ingredients missing or need substitution"

    elif missing:

        status = "Additional ingredients required"

    elif substitutions:

        status = "Possible with substitutions"

    else:

        status = "All detected required ingredients available"

    return {
        "matched": sorted(set(matched)),
        "missing": sorted(set(missing)),
        "missing_essential": sorted(
            set(missing_essential)
        ),
        "optional_missing": optional_missing,
        "substitutions": substitutions,
        "query_match_ratio": query_match,
        "exact_coverage": exact_coverage,
        "potential_coverage": potential_coverage,
        "weighted_coverage": weighted_coverage,
        "essential_coverage": essential_coverage,
        "essential_count": essential_count,
        "score": final_score,
        "status": status
    }


def recommend_recipes(ingredients, top_k=5):

    query = prepare_query(ingredients)

    if not query:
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

            ingredients_list = json.loads(
                recipe["ingredients"]
            )

            result = score_recipe(
                recipe["title"],
                ingredients_list,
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
                -item["essential_coverage"],
                -item["exact_coverage"],
                item["recipe_id"]
            )
        )

        return results[:top_k]

    finally:

        connection.close()


def display_results(results):

    for rank, result in enumerate(results, 1):

        print("\n" + "=" * 60)

        print(
            f"RANK {rank}: {result['title']}"
        )

        print("Recipe ID:", result["recipe_id"])
        print("Source:", result["source"])

        print(
            "Matched:",
            ", ".join(result["matched"]) or "None"
        )

        print(
            "Missing:",
            ", ".join(result["missing"]) or "None"
        )

        print(
            "Missing essential:",
            ", ".join(
                result["missing_essential"]
            ) or "None"
        )

        print(
            "Optional missing:",
            ", ".join(
                result["optional_missing"]
            ) or "None"
        )

        print("\nSubstitution suggestions:")

        if result["substitutions"]:

            for substitution in result["substitutions"]:

                print(
                    substitution["required"],
                    "->",
                    substitution["alternative"]
                )

                print(
                    "Reason:",
                    substitution["reason"]
                )

        else:

            print("None")

        print(
            f"\nQuery match ratio: "
            f"{result['query_match_ratio'] * 100:.2f}%"
        )

        print(
            f"Exact required coverage: "
            f"{result['exact_coverage'] * 100:.2f}%"
        )

        print(
            f"Potential substitution coverage: "
            f"{result['potential_coverage'] * 100:.2f}%"
        )

        print(
            f"Weighted coverage: "
            f"{result['weighted_coverage'] * 100:.2f}%"
        )

        print(
            f"Essential coverage: "
            f"{result['essential_coverage'] * 100:.2f}%"
        )

        print(
            f"Recommendation score: "
            f"{result['score']:.4f}"
        )

        print("Status:", result["status"])

        print(
            "Calories:",
            result["calories"]
            if result["calories"] is not None
            else "Not available"
        )


if __name__ == "__main__":

    print("=" * 60)
    print("ENHANCED RECIPE RECOMMENDATION")
    print("=" * 60)

    print("\nPreparing enhanced ingredient index...")

    start = time.perf_counter()

    prepare_database()

    print(
        f"Preparation time: "
        f"{time.perf_counter() - start:.2f} seconds"
    )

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
            sorted(prepare_query(ingredients))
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

    display_results(results)

    print("\n" + "=" * 60)
    print("ENHANCED RECOMMENDATION SUMMARY")
    print("=" * 60)

    print("Recommendations:", len(results))

    if results:

        for metric in [
            "query_match_ratio",
            "exact_coverage",
            "potential_coverage",
            "weighted_coverage",
            "essential_coverage"
        ]:

            average = (
                sum(r[metric] for r in results)
                / len(results)
            )

            print(
                metric.replace("_", " ").title(),
                f": {average * 100:.2f}%"
            )

        print(
            "Recipes with all detected essential ingredients:",
            sum(
                r["essential_count"] > 0
                and not r["missing_essential"]
                for r in results
            )
        )

    print(f"Response time: {elapsed:.2f} ms")

    print("\nEnhanced recommendation completed.")