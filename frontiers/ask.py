
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole


BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = BASE_DIR / "index.json"

RAG_INSTRUCTIONS = """
Ты учебный помощник. Отвечай на русском языке.
Используй только предоставленные учебные фрагменты.
После существенных утверждений указывай ID в квадратных скобках.
Используй только ID из контекста, не придумывай источники.
Если ответа нет, напиши: «В предоставленных материалах ответа нет».
Пиши понятно и по существу.
"""

NO_RAG_INSTRUCTIONS = """
Ты учебный помощник. Отвечай на русском языке,
используя собственные знания, а не учебные материалы.
Не добавляй ссылки и номера источников.
Если не уверен, укажи это. Пиши понятно и по существу.
"""

STOP_WORDS = set("""
что такое это как какой какая какие каких каком какова объясни
сформулируй расскажи почему зачем для при из на в и а или по
с со к от до над под же ли бы является можно нужно определение
понятие сколько где когда чем отличается формулируется вычисляется
описывает зависит влияет
""".split())


def tokenize(text):
    return re.findall(r"[a-zа-яё0-9]+", text.lower())


def load_index():
    if not INDEX_PATH.exists():
        raise FileNotFoundError(
            "Файл index.json не найден. Сначала запустите build_index.py"
        )

    with open(INDEX_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict) or data.get("method") != "tf-idf":
        raise ValueError("Неправильный формат TF-IDF-индекса")

    vocabulary = data.get("vocabulary")
    idf = data.get("idf")
    records = data.get("records")

    if not isinstance(vocabulary, list) or not isinstance(idf, dict):
        raise ValueError("В индексе отсутствует словарь или IDF")

    if not isinstance(records, list) or not records:
        raise ValueError("Индекс пуст или имеет неправильный формат")

    if set(vocabulary) != set(idf):
        raise ValueError("Словарь и IDF не совпадают")

    identifiers = set()

    for number, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Запись {number} должна быть словарём")

        if not {"id", "text", "source", "vector"}.issubset(record):
            raise ValueError(f"В записи {number} отсутствуют поля")

        for field in ("id", "text", "source"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError(f"Некорректное поле {field} в записи {number}")

        if record["id"] in identifiers:
            raise ValueError(f"Повторяющийся ID: {record['id']}")

        identifiers.add(record["id"])

        if not isinstance(record["vector"], dict):
            raise ValueError(f"Некорректный вектор: {record['id']}")

    print(f"Загружено фрагментов: {len(records)}")
    return set(vocabulary), idf, records


def create_query_vector(question, vocabulary, idf):
    tokens = [
        word for word in tokenize(question)
        if word in vocabulary and word not in STOP_WORDS
    ]

    counts = Counter(tokens)
    total = sum(counts.values())

    if not total:
        return {}

    vector = {
        word: count / total * idf[word]
        for word, count in counts.items()
    }

    norm = math.sqrt(sum(value ** 2 for value in vector.values()))

    return {
        word: value / norm
        for word, value in vector.items()
    } if norm else {}


def cosine_similarity(a, b):
    if not a or not b:
        return 0.0

    if len(a) > len(b):
        a, b = b, a

    dot = sum(value * b.get(word, 0) for word, value in a.items())
    norm_a = math.sqrt(sum(value ** 2 for value in a.values()))
    norm_b = math.sqrt(sum(value ** 2 for value in b.values()))

    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def search(records, query_vector, question):
    query_words = [
        word for word in tokenize(question)
        if word not in STOP_WORDS and len(word) > 2
    ]

    results = []

    for record in records:
        words = tokenize(record["text"])
        text = " ".join(words)

        score = cosine_similarity(query_vector, record["vector"])

        for first, second in zip(query_words, query_words[1:]):
            if f"{first} {second}" in text:
                score += 0.30
                break

        if query_words and all(word in words for word in query_words):
            score += 0.10

        results.append({
            "id": record["id"],
            "text": record["text"],
            "source": record["source"],
            "score": score,
            "lexical_score": cosine_similarity(
                query_vector, record["vector"]
            )
        })

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:3]


def ask_gigachat(client, model, instructions, question, results=None):
    if results:
        context = "\n\n".join(
            f"[{item['id']}]\nИсточник: {item['source']}\n{item['text']}"
            for item in results
        )

        question = (
            f"УЧЕБНЫЕ МАТЕРИАЛЫ:\n\n{context}\n\n"
            f"ВОПРОС:\n{question}"
        )

    response = client.chat(Chat(
        model=model,
        messages=[
            Messages(role=MessagesRole.SYSTEM, content=instructions),
            Messages(role=MessagesRole.USER, content=question)
        ]
    ))

    if not response.choices:
        raise ValueError("GigaChat вернул пустой ответ")

    answer = response.choices[0].message.content

    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("В ответе GigaChat отсутствует текст")

    return answer.strip()


def main():
    load_dotenv(BASE_DIR / ".env")

    credentials = os.getenv("GIGACHAT_CREDENTIALS")
    scope = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
    model = os.getenv("LLM_MODEL")
    base_url = os.getenv("GIGACHAT_BASE_URL", "https://api.giga.chat/v1")

    if not credentials or not model:
        raise RuntimeError(
            "Не заданы GIGACHAT_CREDENTIALS или LLM_MODEL в .env"
        )

    vocabulary, idf, records = load_index()

    question = input("\nВведите вопрос: ").strip()

    if not question:
        raise ValueError("Вопрос не может быть пустым")

    query_vector = create_query_vector(question, vocabulary, idf)

    if not query_vector:
        raise ValueError("В вопросе нет значимых слов из словаря корпуса")

    results = search(records, query_vector, question)

    print("\nТРИ НАИБОЛЕЕ ПОДХОДЯЩИХ ФРАГМЕНТА")

    for item in results:
        print(f"\nID: {item['id']}")
        print(f"Сходство: {item['score']:.4f}")
        print(f"TF-IDF: {item['lexical_score']:.4f}")
        print(f"Источник: {item['source']}")
        print(f"Текст: {item['text']}")
        print("-" * 60)

    relevant = [item for item in results if item["score"] >= 0.08]

    print("\nПодключение к GigaChat...")

    with GigaChat(
        base_url=base_url,
        credentials=credentials,
        scope=scope,
        verify_ssl_certs=False
    ) as client:

        print("\nОТВЕТ С RAG")

        if relevant:
            answer = ask_gigachat(
                client, model, RAG_INSTRUCTIONS, question, relevant
            )
            print(answer)

            if not re.search(r"\[F\d+\]", answer):
                print("Предупреждение: в ответе нет ссылок на фрагменты")
        else:
            print("В корпусе не найдено достаточно подходящих фрагментов")

        print("\nОТВЕТ БЕЗ RAG")

        answer = ask_gigachat(
            client, model, NO_RAG_INSTRUCTIONS, question
        )
        print(answer)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nОшибка выполнения программы:")
        print(error)
