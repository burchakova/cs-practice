
import json
import math
import re
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
CORPUS_PATH = BASE_DIR / "corpus.json"
INDEX_PATH = BASE_DIR / "index.json"


def tokenize(text):
    return re.findall(r"[a-zа-яё0-9]+", text.lower())


def load_corpus():
    if not CORPUS_PATH.exists():
        raise FileNotFoundError("Файл corpus.json не найден")

    with open(CORPUS_PATH, "r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list) or not records:
        raise ValueError("Корпус должен быть непустым списком")

    identifiers = set()

    for number, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Запись {number} должна быть словарём")

        if not {"id", "text", "source"}.issubset(record):
            raise ValueError(f"В записи {number} отсутствуют обязательные поля")

        for field in ("id", "text", "source"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError(f"Поле {field} в записи {number} некорректно")

        if record["id"] in identifiers:
            raise ValueError(f"Повторяющийся ID: {record['id']}")

        identifiers.add(record["id"])

    print(f"Загружено фрагментов: {len(records)}")
    return records


def create_tfidf_vectors(records):
    texts = [tokenize(record["text"]) for record in records]

    if not any(texts):
        raise ValueError("В корпусе не найдено слов для индексации")

    document_frequency = Counter()

    for tokens in texts:
        document_frequency.update(set(tokens))

    total = len(records)
    vocabulary = sorted(document_frequency)

    idf = {
        word: math.log((1 + total) / (1 + document_frequency[word])) + 1
        for word in vocabulary
    }

    vectors = []

    for number, tokens in enumerate(texts, start=1):
        counts = Counter(tokens)
        length = len(tokens)

        vector = {
            word: count / length * idf[word]
            for word, count in counts.items()
        } if length else {}

        norm = math.sqrt(sum(value ** 2 for value in vector.values()))

        if norm:
            vector = {
                word: value / norm
                for word, value in vector.items()
            }

        vectors.append(vector)
        print(f"Обработано фрагментов: {number}/{total}")

    return vocabulary, idf, vectors


def save_index(records, vocabulary, idf, vectors):
    index_data = {
        "method": "tf-idf",
        "vocabulary": vocabulary,
        "idf": idf,
        "records": [
            {
                "id": record["id"],
                "text": record["text"],
                "source": record["source"],
                "vector": vector
            }
            for record, vector in zip(records, vectors)
        ]
    }

    with open(INDEX_PATH, "w", encoding="utf-8") as file:
        json.dump(index_data, file, ensure_ascii=False, indent=2)

    print(f"Количество фрагментов: {len(records)}")
    print(f"Количество слов в словаре: {len(vocabulary)}")
    print(f"Индекс сохранён: {INDEX_PATH}")


def main():
    records = load_corpus()
    vocabulary, idf, vectors = create_tfidf_vectors(records)
    save_index(records, vocabulary, idf, vectors)


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as error:
        print("\nОшибка:", error)
        raise SystemExit(1)
