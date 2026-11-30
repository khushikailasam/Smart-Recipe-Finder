import sqlite3
import time
from pathlib import Path

from baseline import (
    prepare_query,
    display_results,
    recommend_recipes as original_recommend
)

DB_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "recipes.db"
)


def prepare_database():

    with sqlite3.connect(DB_FILE) as connection:

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_ingredient_lookup
            ON recipe_ingredients(
                normalized_ingredient,
                recipe_id
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS
            recipe_statistics (
                recipe_id INTEGER PRIMARY KEY,
                requirement_count INTEGER NOT NULL
            )
        """)

        connection.execute(
            "DELETE FROM recipe_statistics"
        )

        connection.execute("""
            INSERT INTO recipe_statistics (
                recipe_id,
                requirement_count
            )

            SELECT
                recipe_id,

                COUNT(DISTINCT normalized_ingredient)
                +
                SUM(
                    CASE
                        WHEN normalized_ingredient IS NULL
                        THEN 1
                        ELSE 0
                    END
                )

            FROM recipe_ingredients

            GROUP BY recipe_id
        """)

        connection.execute("ANALYZE")

        count = connection.execute("""
            SELECT COUNT(*)
            FROM recipe_statistics
        """).fetchone()[0]

        print("Recipe statistics created:", count)


def recommend_recipes(ingredients, top_k=5):

    query = prepare_query(ingredients)

    if not query or top_k <= 0:
        return []

    query_size = len(query)

    placeholders = ",".join(
        "?" for _ in query
    )

    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row

    try:

        sql = f"""
            WITH matches AS (

                SELECT
                    recipe_id,

                    COUNT(
                        DISTINCT normalized_ingredient
                    ) AS match_count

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
                m.match_count,
                s.requirement_count,

                1.0 * m.match_count / ?
                    AS query_match_ratio,

                1.0 * m.match_count
                    / s.requirement_count
                    AS recipe_coverage,

                1.0 * m.match_count /
                (
                    ? + s.requirement_count
                    - m.match_count
                )
                    AS jaccard

            FROM matches m

            JOIN recipe_statistics s
                ON s.recipe_id = m.recipe_id

            JOIN recipes r
                ON r.recipe_id = m.recipe_id

            ORDER BY
                jaccard DESC,
                recipe_coverage DESC,
                query_match_ratio DESC,
                r.recipe_id ASC

            LIMIT ?
        """

        parameters = (
            tuple(sorted(query))
            + (query_size, query_size, top_k)
        )

        rows = connection.execute(
            sql, parameters
        ).fetchall()

        results = []

        for row in rows:

            ingredient_rows = connection.execute("""
                SELECT
                    raw_ingredient,
                    normalized_ingredient

                FROM recipe_ingredients

                WHERE recipe_id = ?
            """, (row["recipe_id"],)).fetchall()

            required = {
                item["normalized_ingredient"]
                for item in ingredient_rows
                if item["normalized_ingredient"]
            }

            unrecognized = [
                item["raw_ingredient"]
                for item in ingredient_rows
                if not item["normalized_ingredient"]
            ]

            matched = query & required
            missing = required - query

            results.append({
                "recipe_id": row["recipe_id"],
                "title": row["title"],
                "source": row["source"],
                "calories": row["calories"],
                "matched": sorted(matched),
                "missing": sorted(missing),
                "unrecognized": unrecognized,
                "match_count": row["match_count"],
                "ingredient_count": row["requirement_count"],
                "query_match_ratio": row["query_match_ratio"],
                "recipe_coverage": row["recipe_coverage"],
                "jaccard": row["jaccard"]
            })

        return results

    finally:

        connection.close()


if __name__ == "__main__":

    print("=" * 60)
    print("OPTIMIZED BASELINE RECOMMENDATION")
    print("=" * 60)

    print("\nPreparing database...")

    start = time.perf_counter()

    prepare_database()

    elapsed = time.perf_counter() - start

    print(
        f"Database preparation time: "
        f"{elapsed:.2f} seconds"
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
        "\nNormalized query:",
        ", ".join(
            sorted(prepare_query(ingredients))
        )
    )

    start = time.perf_counter()

    original = original_recommend(
        ingredients, top_k=5
    )

    original_time = (
        time.perf_counter() - start
    ) * 1000

    start = time.perf_counter()

    optimized = recommend_recipes(
        ingredients, top_k=5
    )

    optimized_time = (
        time.perf_counter() - start
    ) * 1000

    display_results(optimized)

    original_ids = [
        r["recipe_id"] for r in original
    ]

    optimized_ids = [
        r["recipe_id"] for r in optimized
    ]

    print("\n" + "=" * 60)
    print("PERFORMANCE COMPARISON")
    print("=" * 60)

    print("Original recipe IDs:", original_ids)
    print("Optimized recipe IDs:", optimized_ids)

    print(
        "Identical ranking:",
        original_ids == optimized_ids
    )

    print(
        f"Original response time: "
        f"{original_time:.2f} ms"
    )

    print(
        f"Optimized response time: "
        f"{optimized_time:.2f} ms"
    )

    if optimized_time > 0:

        speedup = (
            original_time / optimized_time
        )

        reduction = (
            1 - optimized_time / original_time
        ) * 100

        print(f"Speedup: {speedup:.2f}x")

        print(
            f"Response time reduction: "
            f"{reduction:.2f}%"
        )

    print("\nOptimization test completed.")