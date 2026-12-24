import os
from pathlib import Path

from dotenv import load_dotenv
from gigachat import GigaChat


BASE_DIR = Path(__file__).resolve().parent


def main():
    load_dotenv(BASE_DIR / ".env")

    credentials = os.getenv("GIGACHAT_CREDENTIALS")
    scope = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
    base_url = os.getenv("GIGACHAT_BASE_URL", "https://api.giga.chat/v1")
    model = os.getenv("EMBEDDING_MODEL", "Embeddings")

    if not credentials:
        raise RuntimeError("Не задан GIGACHAT_CREDENTIALS в файле .env.")

    text = (
        "Постоянный ток — электрический ток, сила и направление "
        "которого не изменяются со временем."
    )

    print(f"Модель эмбеддингов: {model}")
    print(f"Текст: {text}\n")

    with GigaChat(
        base_url=base_url,
        credentials=credentials,
        scope=scope,
        verify_ssl_certs=False,
    ) as client:
        response = client.embeddings(
            [text],
            model=model,
        )

    embedding = response.data[0].embedding

    print("Размерность эмбеддинга:", len(embedding))
    print("Первые пять координат:", embedding[:5])


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nОшибка выполнения программы:")
        print(error)