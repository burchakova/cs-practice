
import matplotlib.pyplot as plt
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from load_data import load_data


# Преобразуем сумму продаж в число
def get_amount(row):
    return float(
        row["Amount"].replace("$", "").replace(",", "").strip()
    )


# 1. Линейный график: выручка по месяцам
def create_line_chart(data):
    months = defaultdict(float)

    for row in data:
        date = datetime.strptime(row["Date"], "%d-%b-%y")
        month = date.strftime("%B")
        months[month] += get_amount(row)

    month_names = sorted(
        months,
        key=lambda month: datetime.strptime(month, "%B").month
    )

    values = [months[month] for month in month_names]

    plt.figure(figsize=(10, 5))
    plt.plot(month_names, values, marker="o")

    plt.title("Выручка по месяцам")
    plt.xlabel("Месяц")
    plt.ylabel("Выручка ($)")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig("charts/line_chart.png")
    plt.close()


# 2. Столбчатая диаграмма: выручка по странам
def create_bar_chart(data):
    countries = defaultdict(float)

    for row in data:
        countries[row["Country"]] += get_amount(row)

    names = list(countries.keys())
    values = list(countries.values())

    plt.figure(figsize=(10, 5))
    plt.bar(names, values)

    plt.title("Выручка по странам")
    plt.xlabel("Страна")
    plt.ylabel("Выручка ($)")
    plt.ylim(bottom=0)
    plt.tight_layout()
    plt.savefig("charts/bar_chart.png")
    plt.close()


# 3. Гистограмма: распределение сумм продаж
def create_histogram(data):
    values = [get_amount(row) for row in data]

    plt.figure(figsize=(10, 5))
    plt.hist(values, bins=15)

    plt.title("Распределение сумм продаж")
    plt.xlabel("Сумма продажи ($)")
    plt.ylabel("Количество записей")
    plt.tight_layout()
    plt.savefig("charts/histogram.png")
    plt.close()


# 4. Точечная диаграмма: сумма продаж и количество коробок
def create_scatter_chart(data):
    amounts = [get_amount(row) for row in data]
    boxes = [int(row["Boxes Shipped"]) for row in data]

    plt.figure(figsize=(10, 5))
    plt.scatter(boxes, amounts)

    plt.title("Связь суммы продаж и количества коробок")
    plt.xlabel("Количество коробок")
    plt.ylabel("Сумма продаж ($)")
    plt.tight_layout()
    plt.savefig("charts/scatter_chart.png")
    plt.close()


def main():
    data = load_data()

    project_folder = Path(__file__).resolve().parent.parent
    charts_folder = project_folder / "charts"
    charts_folder.mkdir(exist_ok=True)

    # Сохраняем графики в папку charts
    create_line_chart(data)
    create_bar_chart(data)
    create_histogram(data)
    create_scatter_chart(data)

    print("Все четыре графика успешно созданы!")
    print("Графики находятся в папке charts.")


if __name__ == "__main__":
    main()
