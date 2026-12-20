import json
import re
import shutil
from pathlib import Path

from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parent
SOURCES_DIR = BASE_DIR / "sources"
CONVERTED_DIR = BASE_DIR / "converted_txt"
OUTPUT_PATH = BASE_DIR / "corpus.json"

TARGET_WORDS = 120
MIN_WORDS = 80
MAX_WORDS = 180

# Формулы и ключевые определения, которые в исходных PDF могут быть картинками
# или извлекаться с искажениями. Внесены вручную по смыслу разделов 1.1–1.8.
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


def clean_page(text: str) -> str:
    cleaned = []

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.match(r"\d{2}\.\d{2}\.\d{4},", line):
            continue
        if line.startswith(("https://", "http://")):
            continue

        for noise in (
            "Главная", "Новости", "Доступ к бесплатным урокам",
            "Бесплатные онлайн учебники",
            "Бесплатная подготовка по всем предметам онлайн",
        ):
            line = line.replace(noise, " ")

        if "© Физикон" in line or "E-mail:" in line:
            continue

        line = re.sub(r"\s+", " ", line).strip()
        if line:
            cleaned.append(line)

    text = " ".join(cleaned)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+(?=[А-ЯЁA-Z])", text)


def count_words(text: str) -> int:
    return len(text.split())


def make_chunks(pages: list[tuple[int, str]]) -> list[list[tuple[str, int]]]:
    sentences = []

    for page_number, text in pages:
        for sentence in split_sentences(text):
            sentence = sentence.strip()
            if count_words(sentence) >= 5:
                sentences.append((sentence, page_number))

    chunks = []
    current = []
    current_words = 0

    for sentence, page_number in sentences:
        words = count_words(sentence)

        if current and (
            current_words >= TARGET_WORDS
            or current_words + words > MAX_WORDS
        ):
            chunks.append(current)
            current = []
            current_words = 0

        current.append((sentence, page_number))
        current_words += words

    if current:
        if chunks and current_words < MIN_WORDS:
            combined = chunks[-1] + current
            best_split = None
            best_difference = None

            for split_index in range(1, len(combined)):
                left = combined[:split_index]
                right = combined[split_index:]

                left_words = sum(count_words(s) for s, _ in left)
                right_words = sum(count_words(s) for s, _ in right)

                if (
                    MIN_WORDS <= left_words <= MAX_WORDS
                    and MIN_WORDS <= right_words <= MAX_WORDS
                ):
                    difference = abs(right_words - TARGET_WORDS)

                    if best_difference is None or difference < best_difference:
                        best_split = split_index
                        best_difference = difference

            if best_split is not None:
                chunks[-1] = combined[:best_split]
                chunks.append(combined[best_split:])
            else:
                chunks.append(current)
        else:
            chunks.append(current)

    return chunks


def process_pdf(pdf_path: Path):
    reader = PdfReader(str(pdf_path))
    section_match = re.match(r"(\d+\.\d+)", pdf_path.stem)
    section = section_match.group(1) if section_match else pdf_path.stem
    formula_map = MANUAL_FORMULAS.get(section, {})

    pages_for_chunks = []
    converted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = clean_page(page.extract_text() or "")
        formulas = formula_map.get(page_number, [])

        body_text = text
        if formulas:
            formula_block = " " + " ".join(formulas)
            text = (text + formula_block).strip()

        if text:
            pages_for_chunks.append((page_number, text))
            converted_pages.append((page_number, body_text, formulas))

    return make_chunks(pages_for_chunks), converted_pages, section


def main():
    pdf_files = sorted(SOURCES_DIR.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(
            "В папке sources не найдены PDF-файлы. "
            "Положите исходные PDF в папку sources рядом с make_corpus.py."
        )

    if CONVERTED_DIR.exists():
        shutil.rmtree(CONVERTED_DIR)
    CONVERTED_DIR.mkdir(parents=True, exist_ok=True)

    records = []

    for pdf_path in pdf_files:
        chunks, converted_pages, section = process_pdf(pdf_path)
        url = (
            "https://physics.ru/courses/op25part1/"
            f"content/chapter1/section/paragraph{section.split('.')[1]}/theory.html"
        )

        txt_path = CONVERTED_DIR / f"{pdf_path.stem}.txt"
        with open(txt_path, "w", encoding="utf-8") as file:
            for page_number, text, formulas in converted_pages:
                file.write(f"[Страница {page_number}]\n")
                file.write(text)
                file.write("\n")
                if formulas:
                    for formula in formulas:
                        file.write(f"- {formula}\n")
                file.write("\n")

        for chunk in chunks:
            text = " ".join(sentence for sentence, _ in chunk)
            start_page = min(page for _, page in chunk)
            end_page = max(page for _, page in chunk)

            if count_words(text) < MIN_WORDS:
                continue

            records.append({
                "id": f"F{len(records) + 1:03d}",
                "text": text,
                "source": (
                    f"Электрические цепи постоянного тока, §{section}, "
                    f"стр. {start_page}–{end_page}, {url}"
                ),
            })

        print(f"{pdf_path.name}: {len(chunks)} кандидатов; TXT: {txt_path.name}")

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)

    print("\nПодготовка завершена.")
    print(f"Всего кандидатов: {len(records)}")
    print(f"Файл корпуса: {OUTPUT_PATH}")
    print(f"Промежуточные TXT: {CONVERTED_DIR}")
    if not 50 <= len(records) <= 100:
        print("ПРЕДУПРЕЖДЕНИЕ: по заданию нужно 50–100 фрагментов; проверьте размер корпуса.")


if __name__ == "__main__":
    main()