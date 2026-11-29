import numpy as np


def make_table(rows: int, columns: int) -> list[list[int]]:
    """Создаёт таблицу формы (rows, columns) из чисел от 0 по порядку."""
    return np.arange(rows * columns).reshape(rows, columns).tolist()


def rectangle(matrix, row_start, row_stop, column_start, column_stop):
    """Возвращает прямоугольный фрагмент матрицы обычным срезом."""
    return np.array(matrix)[row_start:row_stop, column_start:column_stop].tolist()


def replace_rectangle(matrix, row_start, row_stop, column_start, column_stop, value):
    """В независимой копии заменяет прямоугольный срез одним значением."""
    result = np.array(matrix).copy()
    result[row_start:row_stop, column_start:column_stop] = value
    return result.tolist()


def matrix_vector_product(matrix, vector):
    """Умножает матрицу на вектор через оператор @."""
    return (np.array(matrix) @ np.array(vector)).tolist()


def matrix_multiply(left, right):
    """Матричное произведение left @ right как обычный список списков."""
    return (np.array(left) @ np.array(right)).tolist()


def transpose_matrix(matrix):
    """Транспонирует матрицу: строки становятся столбцами."""
    return np.array(matrix).T.tolist()


def solve_system(matrix, vector):
    """Решает квадратную систему matrix @ x = vector."""
    return np.linalg.solve(np.array(matrix), np.array(vector)).round(6).tolist()


def tensor_channel_mean(tensor):
    """Усредняет последнюю ось тензора: например RGB-каналы изображения."""
    return np.array(tensor).mean(axis=-1).tolist()


def point_distance(first, second):
    """Евклидово расстояние между двумя точками-векторами."""
    return round(float(np.linalg.norm(np.array(first) - np.array(second))), 6)
