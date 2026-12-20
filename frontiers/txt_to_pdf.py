from pathlib import Path
from pypdf import PdfReader, PdfWriter

SRC = Path("ssau_dc.pdf")
OUT_DIR = Path("sources")
OUT_DIR.mkdir(exist_ok=True)

# Номера страниц PDF (начинаются с 1, как в файле)
# Внимание: в оглавлении номера страниц учебника могут отличаться от номеров PDF на 1-2.
# Ниже указаны номера PDF-страниц, которые соответствуют темам (проверь по факту).
CHUNKS = {
    "1.1. Электрический ток. Сила тока. Плотность тока.pdf": (7, 12),
    "1.2. Закон Ома для участка и полной цепи.pdf": (27, 28),
    "1.3. Последовательное и параллельное соединение проводников.pdf": (30, 32),
    "1.4. Законы Кирхгофа. Расчёт сложных цепей.pdf": (29, 29),  # + 39-40 ниже
    "1.5. Работа, мощность и тепловое действие тока.pdf": (55, 57),
    "1.6. Источники тока. Режимы работы. Соединение источников.pdf": (18, 26),  # + 37-38, 60-65
    "1.7. Измерительные приборы. Шунты и добавочные сопротивления.pdf": (13, 17),
    "1.8. Эквивалентные схемы. Теоремы Тевенена и Нортона.pdf": (41, 54),
}

# Для тем, которые состоят из нескольких диапазонов, добавим отдельные куски
EXTRA_CHUNKS = {
    "1.4. Законы Кирхгофа. Расчёт сложных цепей.pdf": [(39, 40)],
    "1.6. Источники тока. Режимы работы. Соединение источников.pdf": [(37, 38), (60, 65)],
}

def copy_range(reader, writer, start, end):
    for p in range(start - 1, end):
        writer.add_page(reader.pages[p])

def main():
    if not SRC.exists():
        raise FileNotFoundError(f"Положи файл {SRC} в папку frontiers/")
    reader = PdfReader(str(SRC))

    for filename, (start, end) in CHUNKS.items():
        writer = PdfWriter()
        copy_range(reader, writer, start, end)
        for extra_start, extra_end in EXTRA_CHUNKS.get(filename, []):
            copy_range(reader, writer, extra_start, extra_end)
        out_path = OUT_DIR / filename
        with open(out_path, "wb") as f:
            writer.write(f)
        print(f"Создан {out_path}")

    print("Готово.")

if __name__ == "__main__":
    main()