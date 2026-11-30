import json
import sqlite3
import time
import numpy as np

from pathlib import Path
from ingredient_refinement import refine_ingredient


ROOT = Path(__file__).resolve().parent.parent

MODEL_DIR = ROOT / "models"
DB_FILE = ROOT / "data" / "recipes.db"


class SemanticEngine:

    def __init__(self):

        start = time.perf_counter()

        print("Loading trained semantic models...")

        self.ingredient_embeddings = np.load(
            MODEL_DIR / "ingredient_embeddings.npy",
            allow_pickle=False
        )

        with open(
            MODEL_DIR / "embedding_vocabulary.json",
            encoding="utf-8"
        ) as file:

            self.vocabulary = json.load(file)

        with np.load(
            MODEL_DIR / "contrastive_weights.npz",
            allow_pickle=False
        ) as weights:

            self.W1 = weights["W1"]
            self.b1 = weights["b1"]
            self.W2 = weights["W2"]
            self.b2 = weights["b2"]

        self.recipe_embeddings = np.load(
            MODEL_DIR / "recipe_embeddings.npy",
            allow_pickle=False
        )

        self.recipe_ids = np.load(
            MODEL_DIR / "recipe_embedding_ids.npy",
            allow_pickle=False
        )

        assert len(self.recipe_ids) == len(
            self.recipe_embeddings
        )

        assert self.ingredient_embeddings.shape == (
            len(self.vocabulary), 100
        )

        assert self.recipe_embeddings.shape[1] == 64

        assert self.W1.shape == (128, 100)
        assert self.b1.shape == (128,)
        assert self.W2.shape == (64, 128)
        assert self.b2.shape == (64,)

        assert np.isfinite(
            self.recipe_embeddings
        ).all()

        assert np.isfinite(
            self.ingredient_embeddings
        ).all()

        assert len(set(self.recipe_ids.tolist())) == len(
            self.recipe_ids
        )

        assert set(self.vocabulary.values()) == set(
            range(len(self.vocabulary))
        )

        norms = np.linalg.norm(
            self.recipe_embeddings,
            axis=1
        )

        assert np.allclose(norms, 1.0, atol=1e-5)

        print("Ingredient vocabulary:", len(self.vocabulary))

        print(
            "Ingredient embedding shape:",
            self.ingredient_embeddings.shape
        )

        print(
            "Recipe embedding shape:",
            self.recipe_embeddings.shape
        )

        print("Indexed recipes:", len(self.recipe_ids))

        print(
            "Model loading time:",
            round(time.perf_counter() - start, 3),
            "seconds"
        )

        print("Model integrity checks: PASSED")


    def encode(self, vector):

        vector = np.asarray(
            vector,
            dtype=np.float32
        )

        hidden = np.maximum(
            vector @ self.W1.T + self.b1,
            0
        )

        output = (
            hidden @ self.W2.T + self.b2
        )

        norm = np.linalg.norm(
            output,
            axis=-1,
            keepdims=True
        )

        return output / np.maximum(norm, 1e-12)


    def prepare_query(self, ingredients):

        canonical = list(dict.fromkeys(
            refine_ingredient(ingredient)
            for ingredient in ingredients
        ))

        canonical = [
            ingredient
            for ingredient in canonical
            if ingredient
        ]

        tokens = [
            ingredient.replace(" ", "_")
            for ingredient in canonical
        ]

        known = [
            token
            for token in tokens
            if token in self.vocabulary
        ]

        unknown = [
            token
            for token in tokens
            if token not in self.vocabulary
        ]

        return canonical, known, unknown


    def encode_query(self, ingredients):

        canonical, known, unknown = self.prepare_query(
            ingredients
        )

        if not known:

            return None, canonical, known, unknown

        indices = [
            self.vocabulary[token]
            for token in known
        ]

        vector = self.ingredient_embeddings[
            indices
        ].mean(axis=0)

        encoded = self.encode(vector)

        return encoded, canonical, known, unknown


    def search_candidates(self, ingredients, top_k=100):

        vector, canonical, known, unknown = (
            self.encode_query(ingredients)
        )

        if vector is None or top_k <= 0:

            return [], canonical, known, unknown

        similarities = self.recipe_embeddings @ vector

        k = min(
            top_k,
            len(similarities)
        )

        ranked = np.lexsort(
            (self.recipe_ids, -similarities)
        )[:k]

        candidates = []

        for index in ranked:

            candidates.append({
                "recipe_id": int(
                    self.recipe_ids[index]
                ),

                "semantic_similarity": float(
                    similarities[index]
                )
            })

        return candidates, canonical, known, unknown


    def fetch_recipes(self, candidates):

        if not candidates:
            return []

        recipe_ids = [
            candidate["recipe_id"]
            for candidate in candidates
        ]

        placeholders = ",".join(
            "?" for _ in recipe_ids
        )

        connection = sqlite3.connect(DB_FILE)

        connection.row_factory = sqlite3.Row

        try:

            rows = connection.execute(
                f"""
                SELECT recipe_id,
                       title,
                       source,
                       ingredients,
                       instructions,
                       calories,
                       picture_link
                FROM recipes
                WHERE recipe_id IN ({placeholders})
                """,
                recipe_ids
            ).fetchall()

        finally:

            connection.close()

        lookup = {
            row["recipe_id"]: dict(row)
            for row in rows
        }

        results = []

        for candidate in candidates:

            recipe_id = candidate["recipe_id"]

            if recipe_id not in lookup:
                continue

            recipe = lookup[recipe_id]

            recipe["ingredients"] = json.loads(
                recipe["ingredients"]
            )

            recipe["semantic_similarity"] = candidate[
                "semantic_similarity"
            ]

            results.append(recipe)

        return results


    def recommend(self, ingredients, top_k=5):

        candidates, canonical, known, unknown = (
            self.search_candidates(
                ingredients,
                top_k
            )
        )

        recipes = self.fetch_recipes(candidates)

        query_set = set(canonical)

        for recipe in recipes:

            required = {
                refine_ingredient(ingredient)
                for ingredient in recipe["ingredients"]
            }

            required.discard("")

            matched = query_set & required

            missing = required - query_set

            recipe["matched"] = sorted(matched)

            recipe["missing"] = sorted(missing)

            recipe["query_match_ratio"] = (
                len(matched) / len(query_set)
                if query_set else 0
            )

            recipe["recipe_coverage"] = (
                len(matched) / len(required)
                if required else 0
            )

        return recipes, known, unknown


def display_results(results):

    for rank, recipe in enumerate(results, 1):

        print("\n" + "=" * 60)

        print(f"RANK {rank}: {recipe['title']}")

        print("Recipe ID:", recipe["recipe_id"])

        print("Source:", recipe["source"])

        print(
            "Semantic similarity:",
            f"{recipe['semantic_similarity']:.6f}"
        )

        print(
            "Matched:",
            ", ".join(recipe["matched"]) or "None"
        )

        print(
            "Missing:",
            ", ".join(recipe["missing"]) or "None"
        )

        print(
            "Query match ratio:",
            f"{recipe['query_match_ratio'] * 100:.2f}%"
        )

        print(
            "Recipe coverage:",
            f"{recipe['recipe_coverage'] * 100:.2f}%"
        )

        print(
            "Calories:",
            recipe["calories"]
            if recipe["calories"] is not None
            else "Not available"
        )


if __name__ == "__main__":

    print("=" * 60)
    print("LOCAL SEMANTIC RECOMMENDATION ENGINE")
    print("=" * 60)

    engine = SemanticEngine()

    user_input = input(
        "\nEnter available ingredients: "
    )

    ingredients = [
        ingredient.strip()
        for ingredient in user_input.split(",")
        if ingredient.strip()
    ]

    start = time.perf_counter()

    results, known, unknown = engine.recommend(
        ingredients,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    print("\nKnown ingredients:", known)

    print("Unknown ingredients:", unknown)

    display_results(results)

    print("\n" + "=" * 60)
    print("LOCAL SEMANTIC RETRIEVAL SUMMARY")
    print("=" * 60)

    print("Recommendations:", len(results))

    if results:

        print(
            "Average semantic similarity:",
            f"{np.mean([r['semantic_similarity'] for r in results]):.6f}"
        )

        print(
            "Average query match ratio:",
            f"{np.mean([r['query_match_ratio'] for r in results]) * 100:.2f}%"
        )

        print(
            "Average recipe coverage:",
            f"{np.mean([r['recipe_coverage'] for r in results]) * 100:.2f}%"
        )

        print(
            "Average missing ingredients:",
            round(
                np.mean([
                    len(r["missing"])
                    for r in results
                ]),
                2
            )
        )

    print(
        "Response time:",
        f"{elapsed:.2f} ms"
    )

    print("\nLocal semantic recommendation completed.")