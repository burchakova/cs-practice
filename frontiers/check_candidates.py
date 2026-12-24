import json
import re
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
CORPUS_PATH = BASE_DIR / "corpus.json"

MIN_WORDS = 80
MAX_WORDS = 180

MIN_RECORDS = 50
MAX_RECORDS = 100

EXPECTED_SECTIONS = {
    f"1.{number}" for number in range(1, 9)
}


def load_corpus():
    """Загружает корпус учебных материалов."""

    if not CORPUS_PATH.exists():
        raise FileNotFoundError(
            "Файл corpus.json не найден."
        )

    try:
        with open(CORPUS_PATH, "r", encoding="utf-8") as file:
            records = json.load(file)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Ошибка формата JSON: {error}"
        )

    if not isinstance(records, list) or not records:
        raise ValueError(
            "Корпус должен быть непустым списком."
        )

    return records


def check_corpus(records):
    """Проверяет корректность записей корпуса."""

    errors = []

    if not MIN_RECORDS <= len(records) <= MAX_RECORDS:
        errors.append(
            f"Количество записей должно быть от "
            f"{MIN_RECORDS} до {MAX_RECORDS}. "
            f"Сейчас: {len(records)}."
        )

    identifiers = set()
    word_counts = []
    section_counts = Counter()

    for number, record in enumerate(records, start=1):

        if not isinstance(record, dict):
            errors.append(
                f"Запись {number} не является словарём."
            )
            continue

        record_id = record.get("id")
        text = record.get("text")
        source = record.get("source")

        if not isinstance(record_id, str) or not record_id.strip():
            errors.append(
                f"Запись {number}: некорректный ID."
            )
            record_id = f"Запись {number}"

        elif record_id in identifiers:
            errors.append(
                f"Повторяющийся ID: {record_id}."
            )

        else:
            identifiers.add(record_id)

        if not isinstance(text, str) or not text.strip():
            errors.append(
                f"{record_id}: отсутствует текст."
            )
        else:
            words = len(text.split())
            word_counts.append(words)

            if words < MIN_WORDS:
                errors.append(
                    f"{record_id}: слишком короткий текст "
                    f"({words} слов)."
                )

            if words > MAX_WORDS:
                errors.append(
                    f"{record_id}: слишком длинный текст "
                    f"({words} слов)."
                )

            if not re.match(r"§\s*\d+\.\d+", text):
                errors.append(
                    f"{record_id}: текст не начинается с заголовка §1.X."
                )

            text_match = re.match(r"§\s*(\d+\.\d+)", text)
            source_match = (
                re.search(r"§\s*(\d+\.\d+)", source)
                if isinstance(source, str)
                else None
            )

            if (
                text_match
                and source_match
                and text_match.group(1) != source_match.group(1)
            ):
                errors.append(
                    f"{record_id}: § в тексте "
                    f"({text_match.group(1)}) не совпадает "
                    f"с § в источнике ({source_match.group(1)})."
                )

        if not isinstance(source, str) or not source.strip():
            errors.append(
                f"{record_id}: отсутствует источник."
            )

        else:
            match = re.search(
                r"§\s*(\d+\.\d+)",
                source
            )

            if match:
                section_counts[match.group(1)] += 1

            else:
                errors.append(
                    f"{record_id}: не удалось определить "
                    f"раздел источника."
                )

    return errors, identifiers, word_counts, section_counts


def print_results(
    records,
    errors,
    identifiers,
    word_counts,
    section_counts
):
    """Выводит результаты проверки."""

    print("\n" + "=" * 50)
    print("РЕЗУЛЬТАТЫ ПРОВЕРКИ КОРПУСА")
    print("=" * 50)

    print(f"Всего записей: {len(records)}")
    print(f"Уникальных ID: {len(identifiers)}")

    if word_counts:

        print(f"Минимум слов: {min(word_counts)}")
        print(f"Максимум слов: {max(word_counts)}")

        average = sum(word_counts) / len(word_counts)

        print(
            f"Среднее количество слов: {average:.1f}"
        )

        print("\nРаспределение по объёму:")

        for record in records:

            if (
                isinstance(record, dict)
                and isinstance(record.get("text"), str)
            ):
                print(
                    f"{record.get('id', 'Без ID')}: "
                    f"{len(record['text'].split())} слов"
                )

    print("\nРаспределение по разделам:")

    for section in sorted(section_counts):
        print(
            f"§{section}: "
            f"{section_counts[section]} фрагментов"
        )

    missing_sections = (
        EXPECTED_SECTIONS - set(section_counts)
    )

    if missing_sections:
        errors.append(
            "В корпусе отсутствуют разделы: "
            + ", ".join(sorted(missing_sections))
        )

    print("\n" + "=" * 50)
    print("ИТОГ ПРОВЕРКИ")
    print("=" * 50)

    if errors:

        print(f"Обнаружено проблем: {len(errors)}")

        for error in errors:
            print("-", error)

        return False

    print("Все проверки успешно пройдены!")

    return True


def main():

    records = load_corpus()

    errors, identifiers, word_counts, section_counts = (
        check_corpus(records)
    )

    success = print_results(
        records,
        errors,
        identifiers,
        word_counts,
        section_counts
    )

    if not success:
        raise SystemExit(1)


if __name__ == "__main__":

    try:
        main()

    except (FileNotFoundError, ValueError) as error:
        print("\nОшибка:", error)
        raise SystemExit(1)
