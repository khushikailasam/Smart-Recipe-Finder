import sqlite3
import time
import json
import re

from functools import lru_cache

import enhanced_ranker as v1

from ingredient_refinement import (
    refine_ingredient,
    title_match
)

from essential_ingredients import (
    OPTIONAL_PATTERNS
)

from substitution_engine import find_substitution


DB_FILE = v1.DB_FILE

CANDIDATE_LIMIT = 1000


def prepare_database():

    with sqlite3.connect(DB_FILE) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS refined_ingredients (
                ingredient_id INTEGER PRIMARY KEY,
                recipe_id INTEGER NOT NULL,
                canonical_ingredient TEXT
            )
        """)

        connection.execute(
            "DELETE FROM refined_ingredients"
        )

        last_id = 0
        processed = 0

        while True:

            rows = connection.execute("""
                SELECT ingredient_id,
                       recipe_id,
                       raw_ingredient
                FROM recipe_ingredients
                WHERE ingredient_id > ?
                ORDER BY ingredient_id
                LIMIT 10000
            """, (last_id,)).fetchall()

            if not rows:
                break

            batch = [
                (
                    ingredient_id,
                    recipe_id,
                    refine_ingredient(raw) or None
                )
                for ingredient_id, recipe_id, raw in rows
            ]

            connection.executemany("""
                INSERT INTO refined_ingredients
                VALUES (?, ?, ?)
            """, batch)

            last_id = rows[-1][0]

            processed += len(rows)

            if processed % 100000 == 0:
                print("Processed:", processed)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_refined_lookup
            ON refined_ingredients(
                canonical_ingredient,
                recipe_id
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_refined_recipe
            ON refined_ingredients(recipe_id)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS refined_statistics (
                recipe_id INTEGER PRIMARY KEY,
                requirement_count INTEGER NOT NULL
            )
        """)

        connection.execute(
            "DELETE FROM refined_statistics"
        )

        connection.execute("""
            INSERT INTO refined_statistics
            SELECT recipe_id,
                   COUNT(DISTINCT canonical_ingredient)
                   + SUM(
                       CASE
                           WHEN canonical_ingredient IS NULL
                           THEN 1
                           ELSE 0
                       END
                   )
            FROM refined_ingredients
            GROUP BY recipe_id
        """)

        print("Refined ingredients indexed:", processed)


def prepare_query(ingredients):

    return {
        refine_ingredient(item)
        for item in ingredients
        if refine_ingredient(item)
    }


def retrieve_candidates(connection, query):

    expanded = v1.expand_query(query)

    if not expanded:
        return []

    placeholders = ",".join(
        "?" for _ in expanded
    )

    sql = f"""
        SELECT e.recipe_id,

               COUNT(
                   DISTINCT e.canonical_ingredient
               ) AS match_count,

               1.0 * COUNT(
                   DISTINCT e.canonical_ingredient
               ) / MAX(s.requirement_count, 1)
               AS approximate_coverage

        FROM refined_ingredients e

        JOIN refined_statistics s
        ON e.recipe_id = s.recipe_id

        WHERE e.canonical_ingredient
        IN ({placeholders})

        GROUP BY e.recipe_id

        ORDER BY approximate_coverage DESC,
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


def classify_enhanced(title, ingredients):

    results = []

    title_lower = title.lower()

    for raw in ingredients:

        canonical = refine_ingredient(raw)

        category = "supporting"
        weight = 1.0

        reason = "No direct evidence of essential status"

        if not canonical:

            category = "unknown"
            reason = "Ingredient could not be normalized"

        elif any(
            re.search(pattern, raw.lower())
            for pattern in OPTIONAL_PATTERNS
        ):

            category = "optional"
            weight = 0.25
            reason = "Explicit optional ingredient"

        elif title_match(canonical, title):

            category = "essential"
            weight = 3.0
            reason = "Ingredient referenced in recipe title"

        elif (
            re.search(
                r"\b(?:cakes?|pancakes?|muffins?|cookies?)\b",
                title_lower
            )
            and canonical in {
                "all-purpose flour",
                "flour",
                "cake flour",
                "egg"
            }
        ):

            category = "essential"
            weight = 3.0
            reason = "Structural ingredient heuristic"

        results.append({
            "ingredient": raw,
            "canonical": canonical,
            "category": category,
            "weight": weight,
            "reason": reason
        })

    return results


@lru_cache(maxsize=50000)
def cached_substitution(required, query):

    if required and required in query:

        return {
            "required": required,
            "available": required,
            "match_type": "exact",
            "score": 1.0,
            "reason": "Refined exact ingredient match"
        }

    result = find_substitution(
        required,
        query
    )

    if result["match_type"] == "exact":

        return {
            "required": required,
            "available": None,
            "match_type": "missing",
            "score": 0.0,
            "reason": "No refined exact match"
        }

    return result


def score_recipe(title, ingredients, query):

    classified = classify_enhanced(
        title,
        ingredients
    )

    unique = {}

    for item in classified:

        key = (
            item["canonical"]
            or "unknown:" + item["ingredient"]
        )

        if (
            key not in unique
            or item["weight"] > unique[key]["weight"]
        ):
            unique[key] = item

    matched = []
    missing = []
    missing_essential = []
    optional_missing = []
    substitutions = []

    total_weight = 0.0
    achieved_weight = 0.0

    essential_count = 0
    essential_matched = 0

    required_count = 0
    exact_count = 0
    potential_count = 0

    query_tuple = tuple(sorted(query))

    for item in unique.values():

        canonical = item["canonical"]
        category = item["category"]
        weight = item["weight"]

        name = canonical or item["ingredient"]

        total_weight += weight

        if category != "optional":
            required_count += 1

        if category == "essential":
            essential_count += 1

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
                "required": name,
                "alternative": result["available"],
                "score": result["score"],
                "category": category,
                "reason": result["reason"]
            })

            if category == "essential":
                missing_essential.append(name)

        else:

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

    if essential_count:

        essential_score = essential_coverage

        penalty = (
            1 - 0.75 * (1 - essential_coverage)
        )

    else:

        essential_score = 0.0

        penalty = 0.85

    score = (
        0.15 * query_match
        + 0.20 * weighted_coverage
        + 0.30 * essential_score
        + 0.35 * exact_coverage
    )

    final_score = score * penalty

    if missing_essential:

        status = "Detected essential ingredients missing or need substitution"

    elif missing:

        status = "Additional ingredients required"

    elif substitutions:

        status = "Potentially suitable with substitutions"

    else:

        status = "All detected required ingredients available"

    if essential_count == 0:

        status += "; essential classification uncertain"

    return {
        "matched": sorted(set(matched)),
        "missing": sorted(set(missing)),
        "missing_essential": sorted(set(missing_essential)),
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
                -item["exact_coverage"],
                -item["essential_coverage"],
                item["recipe_id"]
            )
        )

        return results[:top_k]

    finally:

        connection.close()


if __name__ == "__main__":

    print("=" * 60)
    print("ENHANCED RECOMMENDATION V2")
    print("=" * 60)

    print("\nPreparing refined ingredient index...")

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
        ", ".join(sorted(prepare_query(ingredients)))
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

    print("\n" + "=" * 60)
    print("ENHANCED V2 SUMMARY")
    print("=" * 60)

    print("Recommendations:", len(results))

    if results:

        for metric in [
            "query_match_ratio",
            "exact_coverage",
            "potential_coverage",
            "weighted_coverage"
        ]:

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

            average_essential = (
                sum(
                    r["essential_coverage"]
                    for r in known
                ) / len(known)
            )

            print(
                f"Detected essential coverage: "
                f"{average_essential * 100:.2f}%"
            )

        else:

            print("Detected essential coverage: N/A")

        print(
            "Recipes with uncertain essential classification:",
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
            "Average required ingredients needing substitutions:",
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

    print("\nEnhanced V2 recommendation completed.")