import sqlite3
import csv

from pathlib import Path
from nutrition_mapper import NutritionMapper

ROOT = Path(__file__).resolve().parent.parent

NUTRITION_DB = ROOT / "data" / "nutrition.db"
RECIPE_DB = ROOT / "data" / "recipes.db"

RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

print("=" * 60)
print("NUTRITION MAPPING REFINEMENT")
print("=" * 60)

mapper = NutritionMapper()

search_patterns = {
    "apple": [
        "Apples, raw%"
    ],
    "water": [
        "Water, tap%"
    ],
    "chicken breast": [
        "Chicken, broilers or fryers, breast%raw%"
    ],
    "cooked rice": [
        "Rice, white, long-grain% cooked%"
    ],
    "cheddar cheese": [
        "Cheese, cheddar%"
    ],
    "sweet potato": [
        "Sweet potato%raw%"
    ],
    "tomato paste": [
        "Tomato products%paste%"
    ],
    "breadcrumbs": [
        "Bread crumbs%",
        "Breadcrumbs%"
    ]
}

connection = sqlite3.connect(NUTRITION_DB)
connection.row_factory = sqlite3.Row

print("\n" + "=" * 60)
print("UNRESOLVED USDA DESCRIPTION SEARCH")
print("=" * 60)

for ingredient, patterns in search_patterns.items():

    print("\nIngredient:", ingredient)

    matches = {}

    for pattern in patterns:

        rows = connection.execute("""
            SELECT
                fdc_id,
                description,
                calories,
                protein,
                carbohydrates,
                fat
            FROM nutrition_foods
            WHERE description LIKE ?
            ORDER BY description
        """, (pattern,)).fetchall()

        for row in rows:

            matches[row["fdc_id"]] = dict(row)

    print("Candidate records:", len(matches))

    for row in matches.values():

        print(
            "FDC ID:", row["fdc_id"],
            "|", row["description"]
        )

        print(
            "Calories:", row["calories"],
            "| Protein:", row["protein"],
            "| Carbs:", row["carbohydrates"],
            "| Fat:", row["fat"]
        )

connection.close()

print("\n" + "=" * 60)
print("RECIPE INGREDIENT FREQUENCY ANALYSIS")
print("=" * 60)

connection = sqlite3.connect(RECIPE_DB)

rows = connection.execute("""
    SELECT
        canonical_ingredient,
        COUNT(*) AS frequency
    FROM refined_ingredients
    WHERE canonical_ingredient IS NOT NULL
      AND canonical_ingredient != ''
    GROUP BY canonical_ingredient
    ORDER BY frequency DESC,
             canonical_ingredient ASC
""").fetchall()

connection.close()

total_unique = len(rows)

total_occurrences = sum(
    frequency for _, frequency in rows
)

mapped_unique = 0
mapped_occurrences = 0

unmapped = []
frequency_results = []

for ingredient, frequency in rows:

    result = mapper.lookup(ingredient)

    mapped = result is not None

    if mapped:

        mapped_unique += 1
        mapped_occurrences += frequency

    else:

        unmapped.append(
            (ingredient, frequency)
        )

    frequency_results.append({
        "ingredient": ingredient,
        "frequency": frequency,
        "mapped": mapped,
        "fdc_id": result["fdc_id"] if mapped else "",
        "usda_description": (
            result["description"] if mapped else ""
        )
    })

print("\n" + "=" * 60)
print("TOP 50 MOST FREQUENT INGREDIENTS")
print("=" * 60)

for rank, row in enumerate(
    frequency_results[:50], 1
):

    status = (
        "MAPPED" if row["mapped"]
        else "UNMAPPED"
    )

    print(
        f"{rank:3d}. "
        f"{row['ingredient']:35s} "
        f"{row['frequency']:8d} | "
        f"{status}"
    )

print("\n" + "=" * 60)
print("TOP 50 UNMAPPED INGREDIENTS")
print("=" * 60)

for rank, (ingredient, frequency) in enumerate(
    unmapped[:50], 1
):

    print(
        f"{rank:3d}. "
        f"{ingredient:35s} "
        f"{frequency:8d}"
    )

unique_coverage = (
    mapped_unique / total_unique * 100
    if total_unique else 0
)

occurrence_coverage = (
    mapped_occurrences / total_occurrences * 100
    if total_occurrences else 0
)

print("\n" + "=" * 60)
print("FINAL MAPPING COVERAGE SUMMARY")
print("=" * 60)

print("Unique refined ingredients:", total_unique)

print("Total ingredient occurrences:", total_occurrences)

print("Mapped unique ingredients:", mapped_unique)

print("Mapped ingredient occurrences:", mapped_occurrences)

print("Unmapped unique ingredients:", len(unmapped))

print(
    "Unique ingredient coverage:",
    f"{unique_coverage:.2f}%"
)

print(
    "Frequency-weighted mapping coverage:",
    f"{occurrence_coverage:.2f}%"
)

output_file = (
    RESULTS_DIR / "nutrition_mapping_coverage.csv"
)

with open(
    output_file,
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=[
            "ingredient",
            "frequency",
            "mapped",
            "fdc_id",
            "usda_description"
        ]
    )

    writer.writeheader()
    writer.writerows(frequency_results)

print("\nResults saved to:", output_file)

print("\nNutrition mapping inspection completed.")