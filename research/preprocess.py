import json
import re
import csv
import hashlib
from pathlib import Path
from collections import Counter

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUTPUT_FILE = DATA_DIR / "recipes_cleaned.csv"

FILES = {
    "Allrecipes": "recipes_raw_nosource_ar.json",
    "Epicurious": "recipes_raw_nosource_epi.json",
    "Food Network": "recipes_raw_nosource_fn.json"
}

stats = Counter()
source_counts = Counter()
seen_recipes = set()


def clean_text(text):
    if not isinstance(text, str):
        return ""

    text = re.sub(
        r"\bADVERTISEMENT\b",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def clean_ingredients(ingredients):
    if not isinstance(ingredients, list):
        return []

    cleaned = []
    seen = set()

    for ingredient in ingredients:
        if not isinstance(ingredient, str):
            continue

        original = ingredient
        ingredient = clean_text(ingredient)

        if "ADVERTISEMENT" in original.upper():
            stats["advertisement_entries_cleaned"] += 1

        if not ingredient:
            stats["empty_ingredients_removed"] += 1
            continue

        key = ingredient.casefold()

        if key in seen:
            stats["duplicate_ingredients_removed"] += 1
            continue

        seen.add(key)
        cleaned.append(ingredient)

    return cleaned


def clean_instructions(instructions):
    if not isinstance(instructions, str):
        return ""

    lines = instructions.splitlines()
    cleaned = []
    seen = set()

    for line in lines:
        line = clean_text(line)

        if not line:
            continue

        key = line.casefold()

        if key in seen:
            stats["duplicate_instruction_lines_removed"] += 1
            continue

        seen.add(key)
        cleaned.append(line)

    return "\n".join(cleaned)


def recipe_signature(title, ingredients, instructions):
    content = json.dumps(
        [
            title.casefold(),
            sorted(i.casefold() for i in ingredients),
            instructions.casefold()
        ],
        ensure_ascii=False
    )

    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8",
    newline=""
) as output:

    writer = csv.DictWriter(
        output,
        fieldnames=[
            "recipe_id",
            "source",
            "original_id",
            "title",
            "ingredients",
            "instructions",
            "picture_link",
            "ingredient_count"
        ]
    )

    writer.writeheader()

    recipe_id = 0

    for source, filename in FILES.items():

        print("\n" + "=" * 60)
        print("PROCESSING:", source)
        print("=" * 60)

        with open(
            DATA_DIR / filename,
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        records = (
            data.items()
            if isinstance(data, dict)
            else enumerate(data)
        )

        for original_id, recipe in records:

            stats["raw_recipes"] += 1

            if not isinstance(recipe, dict):
                stats["incomplete_recipes_removed"] += 1
                continue

            title = clean_text(recipe.get("title"))

            ingredients = clean_ingredients(
                recipe.get("ingredients")
            )

            instructions = clean_instructions(
                recipe.get("instructions")
            )

            picture_link = recipe.get("picture_link")

            if not title or not ingredients or not instructions:
                stats["incomplete_recipes_removed"] += 1
                continue

            signature = recipe_signature(
                title,
                ingredients,
                instructions
            )

            if signature in seen_recipes:
                stats["duplicate_recipes_removed"] += 1
                continue

            seen_recipes.add(signature)

            recipe_id += 1

            writer.writerow({
                "recipe_id": recipe_id,
                "source": source,
                "original_id": original_id,
                "title": title,
                "ingredients": json.dumps(
                    ingredients,
                    ensure_ascii=False
                ),
                "instructions": instructions,
                "picture_link": picture_link or "",
                "ingredient_count": len(ingredients)
            })

            stats["cleaned_recipes"] += 1
            source_counts[source] += 1

            if recipe_id % 5000 == 0:
                print("Cleaned recipes:", recipe_id)

        print(
            "Completed:",
            source,
            "| Recipes retained:",
            source_counts[source]
        )

        del records, data


print("\n" + "=" * 60)
print("FINAL PREPROCESSING SUMMARY")
print("=" * 60)

for key, value in stats.items():
    print(
        key.replace("_", " ").title(),
        ":",
        value
    )

print("\nRecipes retained by source:")

for source, count in source_counts.items():
    print(source, ":", count)

if stats["raw_recipes"]:
    retention = (
        stats["cleaned_recipes"]
        / stats["raw_recipes"]
        * 100
    )

    print(f"\nData retention: {retention:.2f}%")

print("\nOutput file:", OUTPUT_FILE)

print(
    f"Output size: "
    f"{OUTPUT_FILE.stat().st_size / (1024 * 1024):.2f} MB"
)

print("\nPreprocessing completed successfully.")