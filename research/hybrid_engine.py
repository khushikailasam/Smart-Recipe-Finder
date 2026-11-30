import time
import numpy as np

from semantic_engine import SemanticEngine

import optimized_baseline as baseline
import enhanced_ranker_v2 as v2
import enhanced_ranker as v1


SEMANTIC_CANDIDATES = 300
EXACT_CANDIDATES = 300


class HybridEngine:

    def __init__(self):

        self.semantic = SemanticEngine()

        self.embedding_lookup = {
            int(recipe_id): index
            for index, recipe_id in enumerate(
                self.semantic.recipe_ids
            )
        }

        print("Hybrid recommendation engine initialized.")


    def retrieve_candidates(self, ingredients):

        semantic_candidates, canonical, known, unknown = (
            self.semantic.search_candidates(
                ingredients,
                top_k=SEMANTIC_CANDIDATES
            )
        )

        exact_candidates = baseline.recommend_recipes(
            ingredients,
            top_k=EXACT_CANDIDATES
        )

        query_vector, _, _, _ = (
            self.semantic.encode_query(ingredients)
        )

        combined = {}

        for candidate in semantic_candidates:

            recipe_id = candidate["recipe_id"]

            combined[recipe_id] = {
                "recipe_id": recipe_id,
                "semantic_similarity": candidate[
                    "semantic_similarity"
                ],
                "retrieval_source": "Semantic"
            }

        for candidate in exact_candidates:

            recipe_id = candidate["recipe_id"]

            if recipe_id in combined:

                combined[recipe_id][
                    "retrieval_source"
                ] = "Semantic + Exact"

                continue

            similarity = None

            index = self.embedding_lookup.get(
                recipe_id
            )

            if query_vector is not None and index is not None:

                similarity = float(
                    self.semantic.recipe_embeddings[index]
                    @ query_vector
                )

            combined[recipe_id] = {
                "recipe_id": recipe_id,
                "semantic_similarity": similarity,
                "retrieval_source": "Exact"
            }

        statistics = {
            "semantic_candidates": len(
                semantic_candidates
            ),
            "exact_candidates": len(
                exact_candidates
            ),
            "combined_candidates": len(combined),
            "duplicate_candidates": (
                len(semantic_candidates)
                + len(exact_candidates)
                - len(combined)
            ),
            "known_ingredients": known,
            "unknown_ingredients": unknown
        }

        return (
            list(combined.values()),
            set(canonical),
            statistics
        )


    def calculate_score(self, recipe, query):

        result = v2.score_recipe(
            recipe["title"],
            recipe["ingredients"],
            query
        )

        q = result["query_match_ratio"]

        c = result["exact_coverage"]

        w = result["weighted_coverage"]

        e = result["essential_coverage"]

        similarity = recipe["semantic_similarity"]

        if similarity is None:

            d = None

        else:

            d = float(np.clip(
                (similarity + 1) / 2,
                0,
                1
            ))

        balance = (
            2 * q * c / (q + c)
            if q + c > 0
            else 0
        )

        components = [
            (0.30, balance),
            (0.25, c),
            (0.15, w)
        ]

        if d is not None:

            components.append(
                (0.20, d)
            )

        if result["essential_count"] > 0:

            components.append(
                (0.10, e)
            )

            penalty = 1 - 0.75 * (1 - e)

        else:

            penalty = 0.90

        total_weight = sum(
            weight
            for weight, value in components
        )

        score = sum(
            weight * value
            for weight, value in components
        ) / total_weight

        score *= penalty

        result["balanced_score"] = balance

        result["semantic_similarity"] = similarity

        result["semantic_score"] = d

        result["hybrid_score"] = score

        result["score"] = score

        return result


    def recommend(self, ingredients, top_k=5):

        if not ingredients or top_k <= 0:

            return [], {}

        candidates, query, statistics = (
            self.retrieve_candidates(ingredients)
        )

        if not query or not candidates:

            return [], statistics

        recipes = self.semantic.fetch_recipes(
            candidates
        )

        candidate_lookup = {
            candidate["recipe_id"]: candidate
            for candidate in candidates
        }

        results = []

        for recipe in recipes:

            result = self.calculate_score(
                recipe,
                query
            )

            candidate = candidate_lookup[
                recipe["recipe_id"]
            ]

            result.update({
                "recipe_id": recipe["recipe_id"],
                "title": recipe["title"],
                "source": recipe["source"],
                "ingredients": recipe["ingredients"],
                "instructions": recipe["instructions"],
                "picture_link": recipe["picture_link"],
                "calories": recipe["calories"],
                "retrieval_source": candidate[
                    "retrieval_source"
                ]
            })

            results.append(result)

        results.sort(
            key=lambda item: (
                -item["hybrid_score"],
                -item["exact_coverage"],
                -item["query_match_ratio"],
                item["recipe_id"]
            )
        )

        return results[:top_k], statistics


def display_summary(results, statistics, elapsed):

    print("\n" + "=" * 60)
    print("HYBRID RECOMMENDATION SUMMARY")
    print("=" * 60)

    print(
        "Semantic candidates:",
        statistics.get("semantic_candidates", 0)
    )

    print(
        "Exact candidates:",
        statistics.get("exact_candidates", 0)
    )

    print(
        "Duplicate candidates removed:",
        statistics.get("duplicate_candidates", 0)
    )

    print(
        "Combined candidates:",
        statistics.get("combined_candidates", 0)
    )

    print("Recommendations:", len(results))

    print(
        "Known ingredients:",
        statistics.get("known_ingredients", [])
    )

    print(
        "Unknown ingredients:",
        statistics.get("unknown_ingredients", [])
    )

    if not results:

        print("No recommendations found.")

        return

    metrics = [
        "query_match_ratio",
        "exact_coverage",
        "potential_coverage",
        "weighted_coverage",
        "balanced_score",
        "hybrid_score"
    ]

    for metric in metrics:

        average = np.mean([
            recipe[metric]
            for recipe in results
        ])

        print(
            metric.replace("_", " ").title(),
            f": {average * 100:.2f}%"
        )

    similarities = [
        recipe["semantic_similarity"]
        for recipe in results
        if recipe["semantic_similarity"] is not None
    ]

    if similarities:

        print(
            "Average semantic similarity:",
            f"{np.mean(similarities):.6f}"
        )

    else:

        print("Average semantic similarity: N/A")

    known = [
        recipe
        for recipe in results
        if recipe["essential_count"] > 0
    ]

    if known:

        essential_average = np.mean([
            recipe["essential_coverage"]
            for recipe in known
        ])

        print(
            "Detected essential coverage:",
            f"{essential_average * 100:.2f}%"
        )

    else:

        print("Detected essential coverage: N/A")

    print(
        "Uncertain essential classifications:",
        len(results) - len(known)
    )

    print(
        "Complete exact recipe coverage:",
        sum(
            recipe["exact_coverage"] == 1.0
            for recipe in results
        )
    )

    print(
        "Average missing ingredients without alternatives:",
        round(
            np.mean([
                len(recipe["missing"])
                for recipe in results
            ]),
            2
        )
    )

    print(
        "Average required substitutions:",
        round(
            np.mean([
                sum(
                    item["category"] != "optional"
                    for item in recipe["substitutions"]
                )
                for recipe in results
            ]),
            2
        )
    )

    print(f"Response time: {elapsed:.2f} ms")


if __name__ == "__main__":

    print("=" * 60)
    print("HYBRID RECIPE RECOMMENDATION ENGINE")
    print("=" * 60)

    engine = HybridEngine()

    user_input = input(
        "\nEnter available ingredients: "
    )

    ingredients = [
        ingredient.strip()
        for ingredient in user_input.split(",")
        if ingredient.strip()
    ]

    start = time.perf_counter()

    results, statistics = engine.recommend(
        ingredients,
        top_k=5
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    v1.display_results(results)

    print("\nRETRIEVAL SOURCE DETAILS")

    for rank, recipe in enumerate(results, 1):

        print(
            f"\nRank {rank}: {recipe['title']}"
        )

        print(
            "Retrieval source:",
            recipe["retrieval_source"]
        )

        similarity = recipe["semantic_similarity"]

        print(
            "Semantic similarity:",
            f"{similarity:.6f}"
            if similarity is not None
            else "Not available"
        )

        print(
            "Balanced score:",
            f"{recipe['balanced_score'] * 100:.2f}%"
        )

        print(
            "Hybrid score:",
            f"{recipe['hybrid_score']:.6f}"
        )

    display_summary(
        results,
        statistics,
        elapsed
    )

    print("\nHybrid recommendation completed.")