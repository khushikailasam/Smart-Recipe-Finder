import sqlite3
import json
import csv
import time
import math

from pathlib import Path
from collections import Counter
from functools import lru_cache

from nutrition_estimator import NutritionEstimator


ROOT = Path(__file__).resolve().parent.parent

DB_FILE = ROOT / "data" / "recipes.db"

RESULTS_DIR = ROOT / "results"

RESULTS_DIR.mkdir(exist_ok=True)

BATCH_SIZE = 1000


class CachedNutritionEstimator(NutritionEstimator):

    @lru_cache(maxsize=50000)
    def estimate_ingredient(self, raw_ingredient):

        return super().estimate_ingredient(
            raw_ingredient
        )


def get_range(result, nutrient):

    values = result["nutrient_ranges"].get(
        nutrient
    )

    if values is None:

        return None, None

    return values["minimum"], values["maximum"]


def calculate_database_nutrition():

    start = time.perf_counter()

    print("=" * 60)
    print("DATABASE-WIDE RECIPE NUTRITION ESTIMATION")
    print("=" * 60)

    estimator = CachedNutritionEstimator()

    connection = sqlite3.connect(DB_FILE)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS recipe_nutrition (
            recipe_id INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            total_ingredients INTEGER,
            resolved_ingredients INTEGER,
            range_ingredients INTEGER,
            unresolved_ingredients INTEGER,
            ingredient_coverage REAL,
            calories_min REAL,
            calories_max REAL,
            protein_min REAL,
            protein_max REAL,
            carbohydrates_min REAL,
            carbohydrates_max REAL,
            fat_min REAL,
            fat_max REAL,
            fiber_min REAL,
            fiber_max REAL,
            sodium_min REAL,
            sodium_max REAL,
            partial_calories_min REAL,
            partial_calories_max REAL,
            servings REAL,
            calories_per_serving_min REAL,
            calories_per_serving_max REAL,
            assumptions TEXT,
            unresolved_details TEXT,
            nutrition_source TEXT,
            FOREIGN KEY (recipe_id)
                REFERENCES recipes(recipe_id)
        )
    """)

    connection.commit()

    total_recipes = connection.execute("""
        SELECT COUNT(*) FROM recipes
    """).fetchone()[0]

    print("\nTotal recipes:", total_recipes)

    status_counts = Counter()

    unresolved_reasons = Counter()

    unresolved_names = Counter()

    total_ingredients = 0

    covered_ingredients = 0

    coverage_sum = 0.0

    complete_calorie_recipes = 0

    per_serving_recipes = 0

    processed = 0

    last_id = 0

    try:

        connection.execute("BEGIN")

        connection.execute("""
            DELETE FROM recipe_nutrition
        """)

        while True:

            rows = connection.execute("""
                SELECT
                    recipe_id,
                    title,
                    ingredients,
                    servings
                FROM recipes
                WHERE recipe_id > ?
                ORDER BY recipe_id
                LIMIT ?
            """, (
                last_id,
                BATCH_SIZE
            )).fetchall()

            if not rows:

                break

            batch = []

            for row in rows:

                ingredients = json.loads(
                    row["ingredients"]
                )

                servings = row["servings"]

                if servings is not None:

                    if (
                        not isinstance(
                            servings,
                            (int, float)
                        )
                        or not math.isfinite(servings)
                        or servings <= 0
                    ):

                        servings = None

                result = estimator.estimate_recipe(
                    ingredients,
                    servings=servings
                )

                status_counts[
                    result["status"]
                ] += 1

                total_ingredients += result[
                    "total_ingredients"
                ]

                covered_ingredients += (
                    result["resolved_ingredients"]
                    + result["range_ingredients"]
                )

                coverage_sum += result[
                    "ingredient_coverage"
                ]

                calories_min, calories_max = (
                    get_range(result, "calories")
                )

                protein_min, protein_max = (
                    get_range(result, "protein")
                )

                carbs_min, carbs_max = (
                    get_range(
                        result,
                        "carbohydrates"
                    )
                )

                fat_min, fat_max = (
                    get_range(result, "fat")
                )

                fiber_min, fiber_max = (
                    get_range(result, "fiber")
                )

                sodium_min, sodium_max = (
                    get_range(result, "sodium")
                )

                partial = result[
                    "partial_totals"
                ]["calories"]

                partial_min = (
                    partial["minimum"]
                    if partial is not None
                    else None
                )

                partial_max = (
                    partial["maximum"]
                    if partial is not None
                    else None
                )

                serving_min = None

                serving_max = None

                if (
                    calories_min is not None
                    and calories_max is not None
                ):

                    complete_calorie_recipes += 1

                    if servings is not None:

                        serving_min = (
                            calories_min / servings
                        )

                        serving_max = (
                            calories_max / servings
                        )

                        per_serving_recipes += 1

                for item in result["unresolved"]:

                    unresolved_reasons[
                        item["reason"]
                    ] += 1

                    unresolved_names[
                        item["ingredient"].lower()
                    ] += 1

                batch.append((
                    row["recipe_id"],
                    result["status"],
                    result["total_ingredients"],
                    result["resolved_ingredients"],
                    result["range_ingredients"],
                    result["unresolved_ingredients"],
                    result["ingredient_coverage"],
                    calories_min,
                    calories_max,
                    protein_min,
                    protein_max,
                    carbs_min,
                    carbs_max,
                    fat_min,
                    fat_max,
                    fiber_min,
                    fiber_max,
                    sodium_min,
                    sodium_max,
                    partial_min,
                    partial_max,
                    servings,
                    serving_min,
                    serving_max,
                    json.dumps(
                        result["assumptions"],
                        ensure_ascii=False
                    ),
                    json.dumps(
                        result["unresolved"],
                        ensure_ascii=False
                    ),
                    "USDA SR Legacy 2018 - estimated"
                ))

                processed += 1

                last_id = row["recipe_id"]

            connection.executemany("""
                INSERT INTO recipe_nutrition
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?
                )
            """, batch)

            elapsed = time.perf_counter() - start

            percentage = (
                processed / total_recipes * 100
            )

            speed = (
                processed / elapsed
                if elapsed > 0 else 0
            )

            print(
                f"Processed: {processed:,}"
                f"/{total_recipes:,}"
                f" | {percentage:.2f}%"
                f" | {speed:.2f} recipes/sec"
            )

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_nutrition_status
            ON recipe_nutrition(status)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_nutrition_calories_max
            ON recipe_nutrition(calories_max)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_nutrition_serving_calories
            ON recipe_nutrition(
                calories_per_serving_max
            )
        """)

        stored = connection.execute("""
            SELECT COUNT(*)
            FROM recipe_nutrition
        """).fetchone()[0]

        assert stored == total_recipes

        invalid_partial = connection.execute("""
            SELECT COUNT(*)
            FROM recipe_nutrition
            WHERE status IN (
                'partial_estimate',
                'unavailable'
            )
            AND (
                calories_min IS NOT NULL
                OR calories_max IS NOT NULL
            )
        """).fetchone()[0]

        assert invalid_partial == 0

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()

    elapsed = time.perf_counter() - start

    mean_coverage = (
        coverage_sum / processed * 100
        if processed else 0
    )

    occurrence_coverage = (
        covered_ingredients
        / total_ingredients * 100
        if total_ingredients else 0
    )

    complete_percentage = (
        complete_calorie_recipes
        / processed * 100
        if processed else 0
    )

    summary = {
        "total_recipes": total_recipes,
        "processed_recipes": processed,
        "complete_estimate": status_counts[
            "complete_estimate"
        ],
        "complete_range_estimate": status_counts[
            "complete_range_estimate"
        ],
        "partial_estimate": status_counts[
            "partial_estimate"
        ],
        "unavailable": status_counts[
            "unavailable"
        ],
        "total_ingredient_occurrences": total_ingredients,
        "covered_ingredient_occurrences": covered_ingredients,
        "mean_recipe_ingredient_coverage_percent": mean_coverage,
        "ingredient_occurrence_coverage_percent": occurrence_coverage,
        "complete_calorie_recipes": complete_calorie_recipes,
        "complete_calorie_coverage_percent": complete_percentage,
        "per_serving_calorie_recipes": per_serving_recipes,
        "invalid_partial_calorie_records": invalid_partial,
        "execution_time_seconds": elapsed
    }

    print("\n" + "=" * 60)
    print("DATABASE NUTRITION ESTIMATION SUMMARY")
    print("=" * 60)

    for key, value in summary.items():

        if isinstance(value, float):

            print(
                key.replace("_", " ").capitalize(),
                f": {value:.2f}"
            )

        else:

            print(
                key.replace("_", " ").capitalize(),
                f": {value:,}"
            )

    print("\n" + "=" * 60)
    print("UNRESOLVED INGREDIENT REASONS")
    print("=" * 60)

    for reason, count in (
        unresolved_reasons.most_common()
    ):

        print(f"{count:10,} | {reason}")

    print("\n" + "=" * 60)
    print("TOP 20 UNRESOLVED INGREDIENT STRINGS")
    print("=" * 60)

    for ingredient, count in (
        unresolved_names.most_common(20)
    ):

        print(f"{count:10,} | {ingredient}")

    summary_file = (
        RESULTS_DIR
        / "database_nutrition_summary.json"
    )

    with open(
        summary_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            allow_nan=False
        )

    reasons_file = (
        RESULTS_DIR
        / "nutrition_unresolved_reasons.csv"
    )

    with open(
        reasons_file,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "reason",
            "frequency"
        ])

        writer.writerows(
            unresolved_reasons.most_common()
        )

    ingredients_file = (
        RESULTS_DIR
        / "nutrition_unresolved_ingredients.csv"
    )

    with open(
        ingredients_file,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "ingredient",
            "frequency"
        ])

        writer.writerows(
            unresolved_names.most_common()
        )

    print("\n" + "=" * 60)
    print("DATABASE VERIFICATION")
    print("=" * 60)

    connection = sqlite3.connect(DB_FILE)

    print(
        "Database integrity:",
        connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]
    )

    print(
        "Foreign key errors:",
        len(
            connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()
        )
    )

    print("\nSample complete calorie records:")

    rows = connection.execute("""
        SELECT
            r.recipe_id,
            r.title,
            n.calories_min,
            n.calories_max,
            n.ingredient_coverage
        FROM recipe_nutrition n
        JOIN recipes r
            ON r.recipe_id = n.recipe_id
        WHERE n.calories_max IS NOT NULL
        ORDER BY r.recipe_id
        LIMIT 10
    """).fetchall()

    for row in rows:

        print(
            row[0],
            "|",
            row[1],
            "|",
            f"{row[2]:.2f}-{row[3]:.2f} kcal",
            "|",
            f"Coverage: {row[4] * 100:.2f}%"
        )

    connection.close()

    print("\nCache statistics:")

    print(
        estimator.estimate_ingredient.cache_info()
    )

    print("\nResearch results saved:")

    print(summary_file)

    print(reasons_file)

    print(ingredients_file)

    print(
        "\nDatabase size:",
        f"{DB_FILE.stat().st_size / 1024**2:.2f} MB"
    )

    print(
        "\nDatabase nutrition estimation completed."
    )


if __name__ == "__main__":

    calculate_database_nutrition()