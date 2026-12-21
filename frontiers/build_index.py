import json
import math
import re
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
CORPUS_PATH = BASE_DIR / "corpus.json"
INDEX_PATH = BASE_DIR / "index.json"


def tokenize(text):
    """Разбивает текст на слова для TF-IDF-поиска."""
    return re.findall(r"[a-zа-яё0-9]+", text.lower())


def load_corpus():
    """Загружает и проверяет учебные материалы."""
    if not CORPUS_PATH.exists():
        raise FileNotFoundError("Файл corpus.json не найден")

    with open(CORPUS_PATH, "r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list) or not records:
        raise ValueError("Корпус должен быть непустым списком")

    required_fields = {"id", "text", "source"}
    identifiers = set()

    for number, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Запись {number} должна быть словарём")

        if not required_fields.issubset(record):
            raise ValueError(
                f"В записи {number} отсутствуют обязательные поля"
            )

        for field in ("id", "text", "source"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError(
                    f"Поле {field} в записи {number} пустое или некорректное"
                )

        if record["id"] in identifiers:
            raise ValueError(f"Повторяющийся ID: {record['id']}")

        identifiers.add(record["id"])

    print(f"Загружено фрагментов: {len(records)}")
    return records


def create_tfidf_vectors(records):
    """Создаёт TF-IDF-векторы без внешних моделей и API."""
    tokenized_texts = [tokenize(record["text"]) for record in records]

    if not any(tokenized_texts):
        raise ValueError("В корпусе не найдено слов для индексации")

    document_frequency = Counter()
    for tokens in tokenized_texts:
        document_frequency.update(set(tokens))

    vocabulary = sorted(document_frequency)
    total_documents = len(records)
    idf = {
        word: math.log((1 + total_documents) / (1 + document_frequency[word])) + 1
        for word in vocabulary
    }

    vectors = []
    for number, tokens in enumerate(tokenized_texts, start=1):
        counts = Counter(tokens)
        total_words = len(tokens)

        vector = {}
        if total_words:
            for word, count in counts.items():
                tf = count / total_words
                vector[word] = tf * idf[word]

        norm = math.sqrt(sum(value * value for value in vector.values()))
        if norm:
            vector = {
                word: value / norm
                for word, value in vector.items()
            }

        vectors.append(vector)
        print(f"Обработка фрагмента: {number} из {total_documents}")

    return vocabulary, idf, vectors


def save_index(records, vocabulary, idf, vectors):
    """Сохраняет тексты, словарь и TF-IDF-векторы в index.json."""
    indexed_records = []

    for record, vector in zip(records, vectors):
        indexed_records.append({
            "id": record["id"],
            "text": record["text"],
            "source": record["source"],
            "vector": vector
        })

    index_data = {
        "method": "tf-idf",
        "vocabulary": vocabulary,
        "idf": idf,
        "records": indexed_records
    }

    with open(INDEX_PATH, "w", encoding="utf-8") as file:
        json.dump(index_data, file, ensure_ascii=False, indent=2)

    print("\nИндекс успешно создан!")
    print(f"Количество фрагментов: {len(indexed_records)}")
    print(f"Количество слов в словаре: {len(vocabulary)}")
    print(f"Файл сохранён: {INDEX_PATH}")


def main():
    records = load_corpus()
    vocabulary, idf, vectors = create_tfidf_vectors(records)
    save_index(records, vocabulary, idf, vectors)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nОшибка выполнения программы:")
        print(error)
