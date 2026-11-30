import sqlite3
import json
import time

from pathlib import Path
from itertools import groupby
from collections import Counter


ROOT = Path(__file__).resolve().parent.parent

DB_FILE = ROOT / "data" / "recipes.db"

OUTPUT_FILE = ROOT / "data" / "training_corpus.jsonl"

VOCAB_FILE = ROOT / "data" / "ingredient_vocabulary.json"


def export_training_data():

    connection = sqlite3.connect(DB_FILE)

    vocabulary = Counter()

    total_recipes = 0
    exported_recipes = 0
    skipped_recipes = 0
    total_tokens = 0

    minimum_length = float("inf")
    maximum_length = 0

    print("=" * 60)
    print("WORD2VEC TRAINING CORPUS EXPORT")
    print("=" * 60)

    start = time.perf_counter()

    try:

        cursor = connection.execute("""
            SELECT r.recipe_id,
                   e.canonical_ingredient

            FROM recipes r

            LEFT JOIN refined_ingredients e
            ON r.recipe_id = e.recipe_id

            ORDER BY r.recipe_id,
                     e.ingredient_id
        """)

        with open(
            OUTPUT_FILE,
            "w",
            encoding="utf-8"
        ) as output:

            for recipe_id, rows in groupby(
                cursor,
                key=lambda row: row[0]
            ):

                total_recipes += 1

                ingredients = list(dict.fromkeys(
                    row[1].strip()
                    for row in rows
                    if row[1] and row[1].strip()
                ))

                if len(ingredients) < 2:

                    skipped_recipes += 1
                    continue

                tokens = [
                    ingredient.replace(" ", "_")
                    for ingredient in ingredients
                ]

                record = {
                    "recipe_id": recipe_id,
                    "ingredients": ingredients,
                    "tokens": tokens
                }

                output.write(
                    json.dumps(
                        record,
                        ensure_ascii=False
                    ) + "\n"
                )

                vocabulary.update(tokens)

                exported_recipes += 1
                total_tokens += len(tokens)

                minimum_length = min(
                    minimum_length,
                    len(tokens)
                )

                maximum_length = max(
                    maximum_length,
                    len(tokens)
                )

                if exported_recipes % 10000 == 0:

                    print(
                        "Exported recipes:",
                        exported_recipes
                    )

    finally:

        connection.close()

    with open(
        VOCAB_FILE,
        "w",
        encoding="utf-8"
    ) as output:

        json.dump(
            dict(vocabulary.most_common()),
            output,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 60)
    print("TRAINING CORPUS SUMMARY")
    print("=" * 60)

    print("Total recipes:", total_recipes)

    print("Exported recipes:", exported_recipes)

    print("Skipped recipes:", skipped_recipes)

    print("Total ingredient tokens:", total_tokens)

    print("Unique ingredient tokens:", len(vocabulary))

    if exported_recipes:

        print(
            "Average ingredients per recipe:",
            round(
                total_tokens / exported_recipes,
                2
            )
        )

        print(
            "Minimum ingredients:",
            minimum_length
        )

        print(
            "Maximum ingredients:",
            maximum_length
        )

    print("\nVOCABULARY FREQUENCY ANALYSIS")

    for threshold in [1, 2, 3, 5, 10, 20]:

        count = sum(
            frequency >= threshold
            for frequency in vocabulary.values()
        )

        print(
            f"Ingredients appearing at least "
            f"{threshold} times: {count}"
        )

    print("\nTOP 25 INGREDIENT TOKENS")

    for ingredient, frequency in vocabulary.most_common(25):

        print(
            f"{ingredient}: {frequency}"
        )

    print("\nSAMPLE TRAINING RECORDS")

    with open(
        OUTPUT_FILE,
        encoding="utf-8"
    ) as file:

        for index, line in enumerate(file):

            if index == 3:
                break

            record = json.loads(line)

            print("\nRecipe ID:", record["recipe_id"])

            print("Ingredients:", record["ingredients"])

            print("Tokens:", record["tokens"])

    print("\nOUTPUT FILES")

    print("Training corpus:", OUTPUT_FILE)

    print(
        "Corpus size:",
        round(
            OUTPUT_FILE.stat().st_size / (1024 ** 2),
            2
        ),
        "MB"
    )

    print("Vocabulary:", VOCAB_FILE)

    print(
        "Vocabulary size:",
        round(
            VOCAB_FILE.stat().st_size / (1024 ** 2),
            2
        ),
        "MB"
    )

    print(
        "Execution time:",
        round(time.perf_counter() - start, 2),
        "seconds"
    )

    print("\nTraining corpus export completed.")


if __name__ == "__main__":

    export_training_data()