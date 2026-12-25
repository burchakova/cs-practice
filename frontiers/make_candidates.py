import json
import re
from pathlib import Path
from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parent

SOURCES_DIR = BASE_DIR / "sources"
CONVERTED_DIR = BASE_DIR / "converted_txt"
OUTPUT_PATH = BASE_DIR / "corpus.json"

TARGET_WORDS = 120
MIN_WORDS = 80
MAX_WORDS = 180

MIN_RECORDS = 50
MAX_RECORDS = 100

EXPECTED_SECTIONS = {
    f"1.{number}" for number in range(1, 9)
}

# Реальные названия разделов из PDF.
SECTION_TITLES = {
    "1.1": "Основные понятия электротехники",
    "1.2": "Закон Ома для участка цепи",
    "1.3": "Последовательное и параллельное соединение элементов электрической цепи",
    "1.4": "Законы Кирхгофа",
    "1.5": "Работа и мощность электрического тока",
    "1.6": "Источники тока. Режимы работы. Соединение источников",
    "1.7": "Элементы электрической цепи, электрические схемы",
    "1.8": "Методы расчёта электрических цепей: наложение, эквивалентный генератор, узловые потенциалы, контурные токи",
}


MANUAL_FORMULAS = {
    "1.1": {
        1: [
            "Сила тока: I = Δq / Δt.",
            "Плотность тока: j = I / S.",
            "Постоянный ток — ток, сила и направление которого не изменяются со временем.",
        ],
    },
    "1.2": {
        1: [
            "Закон Ома для участка цепи: I = U / R.",
            "Закон Ома для полной цепи: I = E / (R + r).",
            "Напряжение на клеммах источника: U = E − I · r.",
            "Закон Ома для неоднородного участка: I · R = Δφ + E.",
            "Сопротивление проводника: R = ρ · l / S.",
        ],
    },
    "1.3": {
        1: [
            "Последовательное соединение: R = R1 + R2 + ... + Rn; U = U1 + U2 + ... + Un; I = const.",
            "Параллельное соединение: 1/R = 1/R1 + 1/R2 + ... + 1/Rn; I = I1 + I2 + ... + In; U = const.",
            "Для двух параллельных резисторов: R = R1 · R2 / (R1 + R2).",
            "Для n одинаковых параллельных резисторов: R_общ = R / n.",
        ],
    },
    "1.4": {
        1: [
            "Первый закон Кирхгофа: Σ I_k = 0.",
            "Второй закон Кирхгофа: Σ I_k R_k = Σ E_k.",
            "Число независимых уравнений по первому закону: n − 1.",
            "Число независимых уравнений по второму закону: m − n + 1.",
        ],
    },
    "1.5": {
        1: [
            "Работа тока: A = I · U · Δt.",
            "Закон Джоуля — Ленца: Q = I² · R · Δt.",
            "Мощность тока: P = A / Δt = I · U = I² · R = U² / R.",
            "Полная мощность источника: P_ист = E · I.",
            "Мощность потерь внутри источника: P_вн = I² · r.",
            "Мощность во внешней цепи: P_внеш = U · I = I² · R.",
        ],
    },
    "1.6": {
        1: [
            "Ток короткого замыкания: I = E / r.",
            "Режим холостого хода: U = E.",
            "Согласованный режим: R = r; P_max = E² / (4r); КПД = 50%.",
            "КПД источника: η = R / (R + r).",
            "Последовательное соединение n источников: I = nE / (R + nr).",
            "Параллельное соединение n источников: I = E / (R + r/n).",
        ],
    },
    "1.7": {
        1: [
            "Амперметр включается последовательно; его внутреннее сопротивление мало.",
            "Вольтметр включается параллельно; его внутреннее сопротивление велико.",
            "Косвенное измерение сопротивления: R = U / I.",
            "Шунт включается параллельно прибору; добавочное сопротивление — последовательно.",
        ],
    },
    "1.8": {
        1: [
            "Эквивалентность реального источника напряжения и тока: J = E / r.",
            "Теорема Тевенена: E_экв = U_хх; R_экв — входное сопротивление при закороченных источниках ЭДС.",
            "Теорема Нортона: J_экв = I_кз; R_экв определяется так же, как в теореме Тевенена.",
            "Принцип наложения: ток в ветви равен алгебраической сумме токов от каждого источника.",
        ],
    },
}


def count_words(text):
    """Подсчитывает количество слов."""
    return len(text.split())


def clean_page(text):
    """Очищает текст страницы от лишних элементов."""

    cleaned = []

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        if re.fullmatch(r"\d{1,3}", line):
            continue

        if re.match(r"\d{2}\.\d{2}\.\d{4},", line):
            continue

        if line.startswith(("https://", "http://")):
            continue

        noise_words = (
            "Главная",
            "Новости",
            "Доступ к бесплатным урокам",
            "Бесплатные онлайн учебники",
            "Бесплатная подготовка по всем предметам онлайн",
        )

        for noise in noise_words:
            line = line.replace(noise, " ")

        if "© Физикон" in line or "E-mail:" in line:
            continue

        line = re.sub(r"\s+", " ", line).strip()

        if line:
            cleaned.append(line)

    return " ".join(cleaned)


def split_sentences(text):
    """Разделяет текст на предложения."""
    return re.split(
        r"(?<=[.!?])\s+(?=[А-ЯЁA-Z])",
        text
    )


def make_chunks(pages):
    """Формирует фрагменты заданного объёма."""

    sentences = []

    for page_number, text in pages:

        for sentence in split_sentences(text):

            sentence = sentence.strip()

            if count_words(sentence) >= 5:
                sentences.append((sentence, page_number))

    # Разбиваем слишком длинные предложения на части,
    # чтобы не превышать MAX_WORDS.
    prepared = []

    for sentence, page_number in sentences:

        words = sentence.split()

        if len(words) > MAX_WORDS:

            for start in range(0, len(words), TARGET_WORDS):

                part = " ".join(
                    words[start:start + TARGET_WORDS]
                )

                prepared.append((part, page_number))

        else:
            prepared.append((sentence, page_number))

    chunks = []
    current = []
    current_words = 0

    for sentence, page_number in prepared:

        words = count_words(sentence)

        if current and current_words + words > MAX_WORDS:

            chunks.append(current)

            current = []
            current_words = 0

        current.append((sentence, page_number))
        current_words += words

        if current_words >= TARGET_WORDS:

            chunks.append(current)

            current = []
            current_words = 0

    if current:

        if chunks:

            previous = chunks[-1]

            combined = previous + current

            combined_words = sum(
                count_words(sentence)
                for sentence, _ in combined
            )

            if combined_words <= MAX_WORDS:

                chunks[-1] = combined

            else:

                # Переносим предложения из предыдущего фрагмента
                # в последний, чтобы увеличить его.
                while (
                    sum(count_words(s) for s, _ in current)
                    < MIN_WORDS
                    and len(previous) > 1
                ):

                    candidate = previous[-1]

                    if (
                        sum(count_words(s) for s, _ in previous[:-1])
                        < MIN_WORDS
                    ):
                        break

                    previous.pop()
                    current.insert(0, candidate)

        else:
            chunks.append(current)

    return chunks


def process_pdf(pdf_path):
    """Извлекает текст и формулы из PDF."""

    try:
        reader = PdfReader(str(pdf_path))
    except Exception as error:
        raise ValueError(
            f"Не удалось открыть {pdf_path.name}: {error}"
        )

    if reader.is_encrypted:
        raise ValueError(
            f"PDF защищён паролем: {pdf_path.name}"
        )

    section_match = re.match(
        r"(\d+\.\d+)",
        pdf_path.stem
    )

    if not section_match:
        raise ValueError(
            f"Некорректное название PDF: {pdf_path.name}. "
            "Ожидается формат 1.1, 1.2 и т. д."
        )

    section = section_match.group(1)

    if section not in EXPECTED_SECTIONS:
        raise ValueError(
            f"Неожиданный раздел: {section}"
        )

    formula_map = MANUAL_FORMULAS.get(section, {})

    pages_for_chunks = []
    converted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = clean_page(
            page.extract_text() or ""
        )

        formulas = formula_map.get(page_number, [])

        body_text = text

        if formulas:
            text = (
                text + " " + " ".join(formulas)
            ).strip()

        if text:

            pages_for_chunks.append(
                (page_number, text)
            )

            converted_pages.append(
                (page_number, body_text, formulas)
            )

    chunks = make_chunks(pages_for_chunks)

    return chunks, converted_pages, section


def validate_chunks(chunks, filename, heading):
    """Проверяет объём каждого фрагмента с учётом заголовка."""

    valid_chunks = []

    for number, chunk in enumerate(chunks, start=1):

        body = " ".join(
            sentence for sentence, _ in chunk
        )

        text = f"{heading}. {body}"

        words = count_words(text)

        if MIN_WORDS <= words <= MAX_WORDS:

            valid_chunks.append(chunk)

        else:

            print(
                f"Предупреждение: {filename}, "
                f"фрагмент {number} содержит {words} слов."
            )

    return valid_chunks


def main():

    if not SOURCES_DIR.exists():
        raise FileNotFoundError(
            "Папка sources не найдена."
        )

    pdf_files = sorted(
        SOURCES_DIR.glob("*.pdf")
    )

    if not pdf_files:
        raise FileNotFoundError(
            "В папке sources не найдены PDF-файлы."
        )

    CONVERTED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    records = []
    processed_sections = set()

    for pdf_path in pdf_files:

        chunks, converted_pages, section = process_pdf(
            pdf_path
        )

        processed_sections.add(section)

        heading = f"§{section} {SECTION_TITLES.get(section, '')}".strip()

        valid_chunks = validate_chunks(
            chunks,
            pdf_path.name,
            heading
        )

        url = (
            "https://physics.ru/courses/op25part1/"
            f"content/chapter1/section/paragraph"
            f"{section.split('.')[1]}/theory.html"
        )

        txt_path = (
            CONVERTED_DIR / f"{pdf_path.stem}.txt"
        )

        with open(
            txt_path,
            "w",
            encoding="utf-8"
        ) as file:

            for page_number, text, formulas in converted_pages:

                file.write(
                    f"[Страница {page_number}]\n"
                )

                file.write(text + "\n")

                for formula in formulas:
                    file.write(f"- {formula}\n")

                file.write("\n")

        for chunk in valid_chunks:

            body = " ".join(
                sentence for sentence, _ in chunk
            )

            text = f"{heading}. {body}"

            start_page = min(
                page for _, page in chunk
            )

            end_page = max(
                page for _, page in chunk
            )

            records.append({
                "id": f"F{len(records) + 1:03d}",
                "text": text,
                "source": (
                    f"Электрические цепи постоянного тока, "
                    f"§{section}, стр. {start_page}–{end_page}, "
                    f"{url}"
                )
            })

        print(
            f"{pdf_path.name}: "
            f"{len(valid_chunks)} корректных фрагментов; "
            f"TXT: {txt_path.name}"
        )

    missing_sections = EXPECTED_SECTIONS - processed_sections

    if missing_sections:

        raise ValueError(
            "Отсутствуют PDF-файлы разделов: "
            + ", ".join(sorted(missing_sections))
        )

    if not MIN_RECORDS <= len(records) <= MAX_RECORDS:

        raise ValueError(
            f"Получено {len(records)} фрагментов. "
            f"Необходимо от {MIN_RECORDS} до {MAX_RECORDS}."
        )

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 50)
    print("ПОДГОТОВКА КОРПУСА ЗАВЕРШЕНА")
    print("=" * 50)

    print(f"Всего фрагментов: {len(records)}")
    print(f"Количество разделов: {len(processed_sections)}")
    print(f"Файл корпуса: {OUTPUT_PATH}")
    print(f"Промежуточные TXT: {CONVERTED_DIR}")


if __name__ == "__main__":

    try:
        main()

    except (FileNotFoundError, ValueError) as error:
        print("\nОшибка:", error)
        raise SystemExit(1)   
