
import re


def tokenize(text: str) -> set[str]:
    """Преобразует текст в множество слов."""
    return set(re.findall(
        r"[а-яёa-z0-9]+",
        text.lower()
    ))


def jaccard_similarity(
    first: str,
    second: str
) -> float:

    words_a = tokenize(first)
    words_b = tokenize(second)

    if not words_a or not words_b:
        return 0.0

    intersection = words_a & words_b
    union = words_a | words_b

    return len(intersection) / len(union)


def calculate_similarity(target, candidate):
    """Вычисляет сходство двух статей."""

    title_score = jaccard_similarity(
        target.title,
        candidate.title
    )

    target_text = (
        (target.description or "") + " " + (target.content or "")
    )

    candidate_text = (
        (candidate.description or "") + " " + (candidate.content or "")
    )

    content_score = jaccard_similarity(
        target_text,
        candidate_text
    )

    type_score = (
        1.0 if target.type == candidate.type else 0.0
    )

    score = (
        0.3 * title_score
        + 0.6 * content_score
        + 0.1 * type_score
    )

    return score


def find_similar_articles(target, candidates, limit):
    """Находит наиболее похожие статьи."""

    results = []

    for candidate in candidates:

        similarity = calculate_similarity(
            target,
            candidate
        )

        if similarity > 0:

            results.append({
                "article_id": candidate.id,
                "title": candidate.title,
                "similarity": similarity,
                "reason": (
                    "Сходство по содержанию, "
                    "заголовку и типу статьи"
                )
            })

    results.sort(
        key=lambda item: item["similarity"],
        reverse=True
    )

    return results[:limit]
