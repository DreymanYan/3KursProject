"""Общие константы приложения."""

ALL = "…"

# Оценки. Коды: 5,4,3,2 — числовая шкала; 1 — зачёт; 0 — незачёт.
GRADE_TO_LABEL = {5: "5", 4: "4", 3: "3", 2: "2", 1: "Зачёт", 0: "Незачёт"}
GRADE_LABEL_TO_CODE = {v: k for k, v in GRADE_TO_LABEL.items()}

# Списки подписей для выпадающего списка в окне экзамена.
GRADE_LABELS_NUMERIC = ["5", "4", "3", "2"]
GRADE_LABELS_PASSFAIL = ["Зачёт", "Незачёт"]

# Тип шкалы у дисциплины.
GRADE_TYPE_NUMERIC = "numeric"
GRADE_TYPE_PASSFAIL = "passfail"

# Для отображения в диалоге дисциплины.
GRADE_TYPE_LABELS = {
    GRADE_TYPE_NUMERIC: "Оценка (2–5)",
    GRADE_TYPE_PASSFAIL: "Зачёт / Незачёт",
}