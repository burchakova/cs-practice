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
Используй только предоставленные учебные фрагменты как источник фактов.
После каждого существенного утверждения указывай ID фрагмента в квадратных
скобках, например [F012]. Используй только те ID, которые присутствуют
в переданном контексте. Никогда не придумывай номера источников.
Если ни один фрагмент не содержит ответа, напиши:
«В предоставленных материалах ответа нет» — и не используй собственные знания.
Пиши понятно и по существу.
"""

NO_RAG_INSTRUCTIONS = """
Ты учебный помощник. Ответь на вопрос на русском языке, используя собственные
знания, а не учебные материалы из базы.
Не добавляй ссылки, номера источников или обозначения вида [F01], [F02].
Если не уверен в ответе, укажи это. Пиши понятно и по существу.
"""

STOP_WORDS = {
    "что", "такое", "это", "как", "какой", "какая", "какие", "каких",
    "каком", "какова", "объясни", "сформулируй", "расскажи", "почему",
    "зачем", "для", "при", "из", "на", "в", "и", "а", "или", "по",
    "с", "со", "к", "от", "до", "над", "под", "же", "ли", "бы",
    "является", "можно", "нужно", "определение", "понятие",
    "сколько", "где", "когда", "чем", "отличается", "формулируется",
    "вычисляется", "описывает", "зависит", "влияет"
}


def tokenize(text):
    """Разбивает текст на слова так же, как при построении индекса."""
    return re.findall(r"[a-zа-яё0-9]+", text.lower())


def load_index():
    """Загружает и проверяет TF-IDF-индекс."""
    if not INDEX_PATH.exists():
        raise FileNotFoundError(
            f"Файл индекса не найден: {INDEX_PATH}. Сначала запустите build_index.py"
        )

    with open(INDEX_PATH, "r", encoding="utf-8") as file:
        index_data = json.load(file)

    if not isinstance(index_data, dict) or index_data.get("method") != "tf-idf":
        raise ValueError(
            "Формат index.json не соответствует TF-IDF. "
            "Сначала заново запустите build_index.py."
        )

    vocabulary = index_data.get("vocabulary")
    idf = index_data.get("idf")
    records = index_data.get("records")

    if not isinstance(vocabulary, list) or not isinstance(idf, dict):
        raise ValueError("В индексе отсутствует словарь TF-IDF.")
    if not isinstance(records, list) or not records:
        raise ValueError("Индекс пуст или имеет неправильный формат.")
    if set(vocabulary) != set(idf):
        raise ValueError("Словарь и значения IDF в индексе не совпадают.")

    identifiers = set()
    for number, record in enumerate(records, start=1):
        required_fields = {"id", "text", "source", "vector"}
        if not isinstance(record, dict) or not required_fields.issubset(record):
            raise ValueError(f"Некорректная запись индекса №{number}.")

        for field in ("id", "text", "source"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError(f"Поле {field} в записи №{number} некорректно.")

        if record["id"] in identifiers:
            raise ValueError(f"Повторяющийся ID: {record['id']}")
        identifiers.add(record["id"])

        if not isinstance(record["vector"], dict):
            raise ValueError(f"Вектор записи {record['id']} имеет неверный формат.")

    print(f"Загружено фрагментов: {len(records)}")
    return set(vocabulary), idf, records


def create_query_vector(question, vocabulary, idf):
    """Создаёт нормированный TF-IDF-вектор вопроса."""
    tokens = [
        word for word in tokenize(question)
        if word in vocabulary and word not in STOP_WORDS
    ]
    counts = Counter(tokens)
    total_words = sum(counts.values())

    if not total_words:
        return {}

    vector = {
        word: (count / total_words) * idf[word]
        for word, count in counts.items()
    }
    norm = math.sqrt(sum(value * value for value in vector.values()))
    if norm:
        vector = {word: value / norm for word, value in vector.items()}
    return vector


def cosine_similarity(a, b):
    """Вычисляет косинусное сходство двух разреженных векторов."""
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    dot_product = sum(value * b.get(word, 0.0) for word, value in a.items())
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if not norm_a or not norm_b:
        return 0.0
    return dot_product / (norm_a * norm_b)


def phrase_bonus(question, record_text):
    """Повышает рейтинг фрагментов с точным названием понятия."""
    query_words = [
        word for word in tokenize(question)
        if word not in STOP_WORDS and len(word) > 2
    ]
    text_words = tokenize(record_text)
    if len(query_words) < 2 or not text_words:
        return 0.0

    text = " ".join(text_words)
    bonus = 0.0

    # Проверяем соседние пары значимых слов вопроса:
    # например, «электрическое сопротивление» или «закон Кирхгофа».
    for first, second in zip(query_words, query_words[1:]):
        phrase = f"{first} {second}"
        if phrase in text:
            bonus = max(bonus, 0.30)

    # Точное совпадение всех значимых слов даёт дополнительный небольшой бонус.
    if all(word in text_words for word in query_words):
        bonus += 0.10

    return bonus


def search(records, query_vector, question, top_k=3):
    """Ранжирует фрагменты по TF-IDF и совпадению ключевых фраз."""
    results = []

    for record in records:
        lexical_score = cosine_similarity(query_vector, record["vector"])
        bonus = phrase_bonus(question, record["text"])
        score = lexical_score + bonus
        results.append({
            "id": record["id"],
            "text": record["text"],
            "source": record["source"],
            "score": score,
            "lexical_score": lexical_score,
        })

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


def ask_gigachat(client, model, messages):
    """Отправляет запрос GigaChat и возвращает текст ответа."""
    response = client.chat(Chat(model=model, messages=messages))

    choices = getattr(response, "choices", None)
    if not choices:
        raise ValueError("GigaChat вернул пустой ответ: отсутствует choices.")

    content = getattr(choices[0].message, "content", None)
    if not isinstance(content, str) or not content.strip():
        raise ValueError("В ответе GigaChat отсутствует текст.")
    return content.strip()


def generate_answers(client, model, question, results):
    """Генерирует ответы с RAG и без RAG с разными инструкциями."""
    # Не передаём модели фрагменты, которые почти не связаны с вопросом.
    relevant_results = [item for item in results if item["score"] >= 0.08]

    print("\n" + "=" * 60)
    print("ОТВЕТ С ИСПОЛЬЗОВАНИЕМ RAG")
    print("=" * 60)

    if not relevant_results:
        print(
            "В корпусе не найдено достаточно подходящих фрагментов. "
            "Попробуйте сформулировать вопрос иначе."
        )
    else:
        context_parts = []
        for fragment in relevant_results:
            context_parts.append(
                f"[{fragment['id']}]\n"
                f"Источник: {fragment['source']}\n"
                f"{fragment['text']}"
            )

        rag_input = (
            "Ответь на вопрос, опираясь на следующие учебные материалы. "
            "Если материал не содержит нужной информации, сообщи об этом.\n\n"
            "УЧЕБНЫЕ МАТЕРИАЛЫ:\n\n"
            f"{'\n\n'.join(context_parts)}\n\n"
            f"ВОПРОС:\n{question}"
        )

        rag_answer = ask_gigachat(
            client,
            model,
            [
                Messages(role=MessagesRole.SYSTEM, content=RAG_INSTRUCTIONS),
                Messages(role=MessagesRole.USER, content=rag_input),
            ],
        )
        print(rag_answer)

        if not re.search(r"\[F\d+\]", rag_answer):
            print(
                "\n[ПРЕДУПРЕЖДЕНИЕ] В ответе модели нет ни одной ссылки "
                "на фрагмент. Возможно, ответ не опирается на корпус."
            )

    print("\n" + "=" * 60)
    print("ОТВЕТ БЕЗ ИСПОЛЬЗОВАНИЯ RAG")
    print("=" * 60)

    answer_without_rag = ask_gigachat(
        client,
        model,
        [
            Messages(role=MessagesRole.SYSTEM, content=NO_RAG_INSTRUCTIONS),
            Messages(role=MessagesRole.USER, content=question),
        ],
    )
    print(answer_without_rag)


def main():
    load_dotenv(BASE_DIR / ".env")

    credentials = os.getenv("GIGACHAT_CREDENTIALS")
    scope = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
    llm_model = os.getenv("LLM_MODEL")
    base_url = os.getenv("GIGACHAT_BASE_URL", "https://api.giga.chat/v1")

    if not credentials:
        raise RuntimeError("Не задан GIGACHAT_CREDENTIALS в файле .env.")
    if not llm_model:
        raise RuntimeError("Не задана модель LLM_MODEL в файле .env.")

    vocabulary, idf, records = load_index()
    question = input("\nВведите вопрос: ").strip()
    if not question:
        raise ValueError("Вопрос не может быть пустым.")

    query_vector = create_query_vector(question, vocabulary, idf)
    if not query_vector:
        raise ValueError(
            "В вопросе нет значимых слов из словаря корпуса. "
            "Попробуйте использовать термины из учебных материалов "
            "(например, «закон Ома», «сопротивление», «Кирхгоф»)."
        )

    results = search(records, query_vector, question, top_k=3)

    print("\n" + "=" * 60)
    print("ТРИ НАИБОЛЕЕ ПОДХОДЯЩИХ ФРАГМЕНТА")
    print("=" * 60)

    for result in results:
        print(f"\nID: {result['id']}")
        print(f"Сходство: {result['score']:.4f}")
        print(f"TF-IDF: {result['lexical_score']:.4f}")
        print(f"Источник: {result['source']}")
        print(f"Текст: {result['text']}")
        print("-" * 60)

    print("\nПодключение к GigaChat...")
    with GigaChat(
        base_url=base_url,
        credentials=credentials,
        scope=scope,
        verify_ssl_certs=False,
    ) as client:
        print("Подключение выполнено.")
        generate_answers(client, llm_model, question, results)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nОшибка выполнения программы:")
        print(error)

