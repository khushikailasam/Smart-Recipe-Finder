import csv
import json
import sqlite3
from pathlib import Path
from collections import Counter

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

CSV_FILE = DATA_DIR / "recipes_cleaned.csv"
DB_FILE = DATA_DIR / "recipes.db"

csv.field_size_limit(10_000_000)

connection = sqlite3.connect(DB_FILE)
cursor = connection.cursor()

cursor.execute("PRAGMA foreign_keys = ON")

cursor.execute("""
CREATE TABLE IF NOT EXISTS recipes (
    recipe_id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    original_id TEXT,
    title TEXT NOT NULL,
    ingredients TEXT NOT NULL,
    instructions TEXT NOT NULL,
    picture_link TEXT,
    ingredient_count INTEGER,
    calories REAL,
    protein REAL,
    carbohydrates REAL,
    fat REAL,
    servings INTEGER,
    nutrition_source TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS recipe_ingredients (
    ingredient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id INTEGER NOT NULL,
    raw_ingredient TEXT NOT NULL,
    normalized_ingredient TEXT,
    is_essential INTEGER,
    FOREIGN KEY (recipe_id)
        REFERENCES recipes(recipe_id)
)
""")

connection.commit()

recipe_batch = []
ingredient_batch = []

source_counts = Counter()

recipe_count = 0
ingredient_count = 0
batch_size = 5000


def insert_batch():
    cursor.executemany("""
        INSERT INTO recipes (
            recipe_id,
            source,
            original_id,
            title,
            ingredients,
            instructions,
            picture_link,
            ingredient_count
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, recipe_batch)

    cursor.executemany("""
        INSERT INTO recipe_ingredients (
            recipe_id,
            raw_ingredient
        )
        VALUES (?, ?)
    """, ingredient_batch)

    recipe_batch.clear()
    ingredient_batch.clear()


print("=" * 60)
print("CREATING RECIPE DATABASE")
print("=" * 60)

try:
    cursor.execute("BEGIN")

    cursor.execute("DELETE FROM recipe_ingredients")
    cursor.execute("DELETE FROM recipes")

    with open(
        CSV_FILE,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            recipe_id = int(row["recipe_id"])

            ingredients = json.loads(
                row["ingredients"]
            )

            recipe_batch.append((
                recipe_id,
                row["source"],
                row["original_id"],
                row["title"],
                row["ingredients"],
                row["instructions"],
                row["picture_link"],
                len(ingredients)
            ))

            for ingredient in ingredients:
                ingredient_batch.append((
                    recipe_id,
                    ingredient
                ))

                ingredient_count += 1

            recipe_count += 1

            source_counts[row["source"]] += 1

            if len(recipe_batch) >= batch_size:
                insert_batch()

                print(
                    "Recipes imported:",
                    recipe_count
                )

    if recipe_batch:
        insert_batch()

    print("\nCreating database indexes...")

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_recipe_title
        ON recipes(title)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_recipe_source
        ON recipes(source)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_recipe_calories
        ON recipes(calories)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_ingredient_recipe
        ON recipe_ingredients(recipe_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_normalized_ingredient
        ON recipe_ingredients(normalized_ingredient)
    """)

    connection.commit()

except Exception:
    connection.rollback()
    connection.close()
    raise

cursor.execute("SELECT COUNT(*) FROM recipes")
total_recipes = cursor.fetchone()[0]

cursor.execute(
    "SELECT COUNT(*) FROM recipe_ingredients"
)
total_ingredients = cursor.fetchone()[0]

cursor.execute("""
    SELECT AVG(ingredient_count)
    FROM recipes
""")
average_ingredients = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(*)
    FROM recipes
    WHERE calories IS NOT NULL
""")
nutrition_count = cursor.fetchone()[0]

cursor.execute("PRAGMA integrity_check")
integrity = cursor.fetchone()[0]

print("\n" + "=" * 60)
print("DATABASE SUMMARY")
print("=" * 60)

print("Total recipes:", total_recipes)
print("Total ingredient entries:", total_ingredients)
print(f"Average ingredients: {average_ingredients:.2f}")
print("Recipes with calorie data:", nutrition_count)
print("Database integrity:", integrity)

print("\nRecipes by source:")

for source, count in source_counts.items():
    print(source, ":", count)

print("\nSample recipes:")

cursor.execute("""
    SELECT recipe_id, title, ingredient_count
    FROM recipes
    ORDER BY recipe_id
    LIMIT 5
""")

for row in cursor.fetchall():
    print(row)

connection.close()

print("\nDatabase location:", DB_FILE)

print(
    f"Database size: "
    f"{DB_FILE.stat().st_size / (1024 * 1024):.2f} MiB"
)

print("\nDatabase created successfully.")