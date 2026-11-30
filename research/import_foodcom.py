import ast
import csv
import json
import math
import sqlite3
import time

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent

DATA = ROOT / "data" / "foodcom"

DB = ROOT / "data" / "foodcom.db"

RESULTS = ROOT / "results"

RESULTS.mkdir(exist_ok=True)

csv.field_size_limit(10000000)


def parse_list(value):

    try:
        result = ast.literal_eval(value)

        return result if isinstance(result, list) else []

    except (ValueError, SyntaxError):
        return []


def valid_number(value):

    try:
        number = float(value)

        if math.isfinite(number) and number >= 0:
            return number

    except (ValueError, TypeError):
        pass

    return None


def clean_text(value):

    return " ".join(str(value or "").split())


def import_dataset():

    start = time.perf_counter()

    connection = sqlite3.connect(DB)

    connection.execute("PRAGMA foreign_keys = ON")

    connection.executescript("""
        CREATE TABLE IF NOT EXISTS recipes (
            recipe_id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            minutes INTEGER,
            description TEXT,
            ingredients TEXT NOT NULL,
            instructions TEXT NOT NULL,
            tags TEXT,
            ingredient_count INTEGER,
            step_count INTEGER,
            calories REAL,
            fat_dv REAL,
            sugar_dv REAL,
            sodium_dv REAL,
            protein_dv REAL,
            saturated_fat_dv REAL,
            carbohydrates_dv REAL,
            average_rating REAL,
            review_count INTEGER DEFAULT 0,
            source TEXT DEFAULT 'Food.com'
        );

        CREATE TABLE IF NOT EXISTS recipe_ingredients (
            recipe_id INTEGER NOT NULL,
            ingredient TEXT NOT NULL,
            FOREIGN KEY(recipe_id)
                REFERENCES recipes(recipe_id)
        );
    """)

    counts = Counter()

    recipe_ids = set()

    try:

        connection.execute("BEGIN")

        connection.execute("DELETE FROM recipe_ingredients")
        connection.execute("DELETE FROM recipes")

        print("=" * 60)
        print("IMPORTING FOOD.COM RECIPES")
        print("=" * 60)

        with open(
            DATA / "RAW_recipes.csv",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            for row in reader:

                counts["raw_recipes"] += 1

                try:
                    recipe_id = int(row["id"])

                except (ValueError, TypeError):

                    counts["invalid_ids"] += 1
                    continue

                title = clean_text(row["name"])

                ingredients = list(dict.fromkeys(
                    clean_text(item).lower()
                    for item in parse_list(row["ingredients"])
                    if isinstance(item, str)
                    and clean_text(item)
                ))

                steps = [
                    clean_text(item)
                    for item in parse_list(row["steps"])
                    if isinstance(item, str)
                    and clean_text(item)
                ]

                instruction_words = set(
                    " ".join(steps).lower().split()
                )

                if (
                    not title
                    or not ingredients
                    or not steps
                    or len(instruction_words) < 5
                    or title.lower() in {
                        "qa", "test", "testing",
                        "dummy", "sample recipe"
                    }
                ):

                    counts["invalid_recipes"] += 1
                    continue

                if recipe_id in recipe_ids:

                    counts["duplicate_ids"] += 1
                    continue

                nutrition = parse_list(row["nutrition"])

                if len(nutrition) == 7:

                    nutrition = [
                        valid_number(value)
                        for value in nutrition
                    ]

                else:

                    nutrition = [None] * 7

                minutes = valid_number(row["minutes"])

                instructions = "\n".join(
                    f"{index}. {step}"
                    for index, step in enumerate(steps, 1)
                )

                connection.execute("""
                    INSERT INTO recipes (
                        recipe_id,
                        title,
                        minutes,
                        description,
                        ingredients,
                        instructions,
                        tags,
                        ingredient_count,
                        step_count,
                        calories,
                        fat_dv,
                        sugar_dv,
                        sodium_dv,
                        protein_dv,
                        saturated_fat_dv,
                        carbohydrates_dv
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?
                    )
                """, (
                    recipe_id,
                    title,
                    minutes,
                    row["description"],
                    json.dumps(ingredients),
                    instructions,
                    json.dumps(parse_list(row["tags"])),
                    len(ingredients),
                    len(steps),
                    *nutrition
                ))

                connection.executemany("""
                    INSERT INTO recipe_ingredients
                    VALUES (?, ?)
                """, [
                    (recipe_id, ingredient)
                    for ingredient in ingredients
                ])

                recipe_ids.add(recipe_id)

                counts["imported_recipes"] += 1

                counts["ingredient_entries"] += len(
                    ingredients
                )

                if nutrition[0] is not None:

                    counts["recipes_with_calories"] += 1

                if counts["imported_recipes"] % 10000 == 0:

                    print(
                        "Imported:",
                        f'{counts["imported_recipes"]:,}'
                    )

        print("\n" + "=" * 60)
        print("PROCESSING USER RATINGS")
        print("=" * 60)

        rating_sums = Counter()

        rating_counts = Counter()

        review_counts = Counter()

        with open(
            DATA / "RAW_interactions.csv",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            for row in reader:

                counts["interactions_processed"] += 1

                try:

                    recipe_id = int(row["recipe_id"])

                    rating = float(row["rating"])

                except (ValueError, TypeError):
                    continue

                if recipe_id not in recipe_ids:
                    continue

                if clean_text(row.get("review")):

                    review_counts[recipe_id] += 1

                if 1 <= rating <= 5:

                    rating_sums[recipe_id] += rating

                    rating_counts[recipe_id] += 1

                    counts["valid_ratings"] += 1

                if counts["interactions_processed"] % 100000 == 0:

                    print(
                        "Interactions processed:",
                        f'{counts["interactions_processed"]:,}'
                    )

        connection.executemany("""
            UPDATE recipes
            SET average_rating = ?,
                review_count = ?
            WHERE recipe_id = ?
        """, [
            (
                rating_sums[recipe_id]
                / rating_counts[recipe_id]
                if rating_counts[recipe_id] else None,
                review_counts[recipe_id],
                recipe_id
            )
            for recipe_id in recipe_ids
        ])

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_foodcom_ingredient
            ON recipe_ingredients(ingredient, recipe_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_foodcom_recipe
            ON recipe_ingredients(recipe_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_foodcom_calories
            ON recipes(calories)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_foodcom_rating
            ON recipes(average_rating)
        """)

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()

    connection = sqlite3.connect(DB)

    print("\n" + "=" * 60)
    print("FOOD.COM DATABASE SUMMARY")
    print("=" * 60)

    for key, value in counts.items():

        print(
            key.replace("_", " ").capitalize(),
            f": {value:,}"
        )

    coverage = (
        counts["recipes_with_calories"]
        / max(counts["imported_recipes"], 1)
        * 100
    )

    print(f"\nCalorie availability: {coverage:.2f}%")

    print(
        "Database integrity:",
        connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]
    )

    print(
        "Foreign key errors:",
        len(connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall())
    )

    print("\nSAMPLE RECIPES")

    rows = connection.execute("""
        SELECT
            title,
            calories,
            minutes,
            step_count,
            average_rating,
            review_count
        FROM recipes
        WHERE calories IS NOT NULL
        ORDER BY review_count DESC
        LIMIT 5
    """).fetchall()

    for row in rows:

        print("\nTitle:", row[0])
        print("Reported calories:", row[1])
        print("Cooking minutes:", row[2])
        print("Cooking steps:", row[3])
        print("Average rating:", row[4])
        print("Reviews:", row[5])

    connection.close()

    summary = dict(counts)

    summary["calorie_availability_percent"] = coverage

    summary["execution_time_seconds"] = (
        time.perf_counter() - start
    )

    with open(
        RESULTS / "foodcom_import_summary.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(summary, file, indent=4)

    print(
        "\nDatabase size:",
        f"{DB.stat().st_size / 1024**2:.2f} MB"
    )

    print(
        "Execution time:",
        f'{summary["execution_time_seconds"]:.2f} seconds'
    )

    print("\nFood.com import completed.")


if __name__ == "__main__":

    import_dataset()