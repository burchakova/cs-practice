
from load_data import load_data
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np


# Преобразование суммы в число
def get_amount(row):
    return float(
        row["Amount"].replace("$", "").replace(",", "").strip()
    )


# 1. Подсчёт общей выручки
def calculate_total(data):
    total = 0

    for row in data:
        total += get_amount(row)

    return total


# 2. Подсчёт выручки по категориям
def calculate_by_category(data, column):
    totals = defaultdict(float)

    for row in data:
        category = row[column]
        totals[category] += get_amount(row)

    return dict(totals)


# 3. Поиск категории с максимальным значением
def find_best_category(totals):
    return max(totals, key=totals.get)


# 4. Подсчёт выручки по месяцам
def calculate_by_month(data):
    totals = defaultdict(float)

    for row in data:
        date = datetime.strptime(row["Date"], "%d-%b-%y")
        month = date.strftime("%B")
        totals[month] += get_amount(row)

    return dict(totals)


# 5. Сравнение двух стран
def compare_countries(totals, country1, country2):
    return totals[country1], totals[country2]


# 6. Подсчёт коробок по продуктам
def calculate_boxes(data):
    totals = defaultdict(int)

    for row in data:
        product = row["Product"]
        boxes = int(row["Boxes Shipped"])
        totals[product] += boxes

    return dict(totals)


# 7. Средняя выручка на одну коробку в записи
def calculate_average_per_box(data):
    values = []

    for row in data:
        amount = get_amount(row)
        boxes = int(row["Boxes Shipped"])
        values.append(amount / boxes)

    return sum(values) / len(values)


# 8. Анализ с помощью NumPy
def numpy_analysis(data):
    results = []

    values = np.array([get_amount(row) for row in data])

    results.append("АНАЛИЗ С ПОМОЩЬЮ NUMPY")
    results.append("")
    results.append("Массив выручки:")
    results.append(f"Форма массива: {values.shape}")
    results.append(f"Средняя сумма продаж: ${values.mean():,.2f}")
    results.append(f"Максимальная сумма продаж: ${values.max():,.2f}")

    above_average = values[values > values.mean()]

    results.append(
        f"Количество значений выше среднего: {len(above_average)}"
    )

    boxes = np.array([
        int(row["Boxes Shipped"]) for row in data
    ])

    table = np.column_stack((values, boxes))

    results.append("")
    results.append("ТАБЛИЦА ИЗ ДВУХ ЧИСЛОВЫХ СТОЛБЦОВ")
    results.append(f"Форма таблицы: {table.shape}")
    results.append("Первые три строки и два столбца:")

    for row in table[:3, :2]:
        results.append(str(row))

    return results


# Основная программа
def main():
    data = load_data()

    total = calculate_total(data)

    countries = calculate_by_category(data, "Country")
    products = calculate_by_category(data, "Product")

    months = calculate_by_month(data)
    boxes = calculate_boxes(data)

    best_country = find_best_category(countries)
    best_product = find_best_category(products)
    most_bought_product = find_best_category(boxes)

    australia, uk = compare_countries(
        countries, "Australia", "UK"
    )

    average = calculate_average_per_box(data)

    results = []

    results.append("АНАЛИЗ ПРОДАЖ ШОКОЛАДА")
    results.append("")
    results.append(f"Строк в файле: {len(data)}")
    results.append(f"Общая выручка: ${total:,.2f}")
    results.append(f"Самая доходная страна: {best_country}")
    results.append(
        f"Выручка этой страны: ${countries[best_country]:,.2f}"
    )
    results.append(f"Самый доходный продукт: {best_product}")
    results.append(
        f"Выручка этого продукта: ${products[best_product]:,.2f}"
    )

    results.append("")
    results.append("Выручка по месяцам:")

    for month, value in sorted(
        months.items(),
        key=lambda item: datetime.strptime(item[0], "%B").month
    ):
        results.append(f"{month}: ${value:,.2f}")

    results.append("")
    results.append(f"Выручка в Австралии: ${australia:,.2f}")
    results.append(f"Выручка в Великобритании: ${uk:,.2f}")
    results.append(f"Самый покупаемый продукт: {most_bought_product}")
    results.append(
        f"Количество коробок: {boxes[most_bought_product]}"
    )
    results.append(
        f"Средняя выручка на одну коробку в записи: ${average:.2f}"
    )

    # Добавляем результаты NumPy
    results.append("")
    results.extend(numpy_analysis(data))

    # Выводим все результаты в консоль
    for result in results:
        print(result)

    # Сохраняем результаты в answers.txt
    project_folder = Path(__file__).resolve().parent.parent
    results_folder = project_folder / "results"
    results_folder.mkdir(exist_ok=True)

    file_path = results_folder / "answers.txt"

    with open(file_path, "w", encoding="utf-8") as file:
        file.write("\n".join(results))

    print("\nРезультаты сохранены в results/answers.txt")


if __name__ == "__main__":
    main()

