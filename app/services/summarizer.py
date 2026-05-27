import re


def build_mock_summary(content: str) -> dict[str, object]:
    words = re.findall(r"\b[\w'-]+\b", content)
    sentences = re.split(r"(?<=[.!?])\s+", content.strip())
    first_sentence = sentences[0][:280] if sentences and sentences[0] else content[:280]
    key_points = [sentence.strip()[:180] for sentence in sentences[:3] if sentence.strip()]
    if not key_points:
        key_points = [content[:180]]

    return {
        "short_summary": first_sentence,
        "word_count": len(words),
        "key_points": key_points,
    }

