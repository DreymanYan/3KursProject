"""Репозитории: CRUD-операции над сущностями базы."""
from database import db_session, execute, fetch, fetch_one, now_str
from constants import (
    GRADE_TO_LABEL, GRADE_LABELS_NUMERIC, GRADE_LABELS_PASSFAIL,
    GRADE_TYPE_NUMERIC, GRADE_TYPE_PASSFAIL,
)


class ValidationError(Exception):
    """Ошибка валидации данных из бизнес-логики."""
    pass


def group_label(name, subgroup_num):
    """Человекочитаемое имя группы с подгруппой."""
    return name if not subgroup_num else f"{name}/{subgroup_num}"


def _is_taken(table, column, value, exclude_id=None,
              extra_where="", extra_params=()):
    sql = f"SELECT id FROM {table} WHERE {column}=? AND deleted=0"
    params = [value]
    if extra_where:
        sql += f" AND {extra_where}"
        params.extend(extra_params)
    if exclude_id is not None:
        sql += " AND id!=?"
        params.append(exclude_id)
    return fetch_one(sql, tuple(params)) is not None


class BaseRepo:
    TABLE = ""

    @classmethod
    def all(cls, order_by="id"):
        return fetch(
            f"SELECT * FROM {cls.TABLE} WHERE deleted=0 ORDER BY {order_by}")

    @classmethod
    def get(cls, id_):
        return fetch_one(f"SELECT * FROM {cls.TABLE} WHERE id=?", (id_,))

    @classmethod
    def soft_delete(cls, id_):
        execute(
            f"UPDATE {cls.TABLE} SET deleted=1, update_date=? WHERE id=?",
            (now_str(), id_))


# -------------------- Группы (список) --------------------
class GroupListRepo(BaseRepo):
    TABLE = "dct_groupList"

    @classmethod
    def create(cls, groupName, startYear, isFull=1, note=""):
        # 1. Восстановление удалённой группы с тем же именем
        deleted = fetch_one(
            "SELECT id FROM dct_groupList WHERE groupName=? AND deleted=1 "
            "ORDER BY id LIMIT 1", (groupName,))
        if deleted:
            with db_session() as conn:
                conn.execute(
                    "UPDATE dct_groupList SET update_date=?, deleted=0, "
                    "startYear=?, isFull=?, note=? WHERE id=?",
                    (now_str(), startYear, int(isFull), note,
                     deleted["id"]))
                # Убеждаемся, что база (0) активна
                base = conn.execute(
                    "SELECT id FROM dct_group WHERE group_id=? "
                    "AND deleted=0 AND subgroupNumber=0 "
                    "ORDER BY id LIMIT 1",
                    (deleted["id"],)).fetchone()
                if base is None:
                    conn.execute(
                        "INSERT INTO dct_group "
                        "(update_date, deleted, group_id, subgroupNumber) "
                        "VALUES (?, 0, ?, 0)",
                        (now_str(), deleted["id"]))
            return deleted["id"]

        # 2. Проверка на дубликат среди активных
        if _is_taken(cls.TABLE, "groupName", groupName):
            raise ValidationError(f"Группа «{groupName}» уже существует")

        # 3. Создание в одной транзакции (два INSERT)
        with db_session() as conn:
            cur = conn.execute(
                f"INSERT INTO {cls.TABLE} "
                "(update_date, deleted, groupName, startYear, isFull, note) "
                "VALUES (?, 0, ?, ?, ?, ?)",
                (now_str(), groupName, startYear, int(isFull), note))
            gl_id = cur.lastrowid
            conn.execute(
                "INSERT INTO dct_group "
                "(update_date, deleted, group_id, subgroupNumber) "
                "VALUES (?, 0, ?, 0)", (now_str(), gl_id))
        return gl_id

    @classmethod
    def update(cls, id_, groupName, startYear, isFull=1, note=""):
        if _is_taken(cls.TABLE, "groupName", groupName, exclude_id=id_):
            raise ValidationError(f"Группа «{groupName}» уже существует")
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, groupName=?, "
            "startYear=?, isFull=?, note=? WHERE id=?",
            (now_str(), groupName, startYear, int(isFull), note, id_))


# -------------------- Подгруппы --------------------
class GroupRepo(BaseRepo):
    TABLE = "dct_group"

    @classmethod
    def by_group_list(cls, group_list_id):
        return fetch(
            "SELECT * FROM dct_group WHERE group_id=? AND deleted=0 "
            "ORDER BY subgroupNumber", (group_list_id,))

    @classmethod
    def create(cls, group_id, subgroupNumber):
        # Проверка активного дубликата
        active = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? "
            "AND subgroupNumber=? AND deleted=0",
            (group_id, subgroupNumber))
        if active:
            raise ValidationError(
                f"У группы уже есть подгруппа с номером {subgroupNumber}")

        # Восстановление удалённой
        deleted = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? "
            "AND subgroupNumber=? AND deleted=1 "
            "ORDER BY id LIMIT 1",
            (group_id, subgroupNumber))
        if deleted:
            execute(
                "UPDATE dct_group SET update_date=?, deleted=0 WHERE id=?",
                (now_str(), deleted["id"]))
            return deleted["id"]

        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, group_id, subgroupNumber) "
            "VALUES (?, 0, ?, ?)",
            (now_str(), group_id, subgroupNumber))

    @classmethod
    def is_split(cls, group_list_id):
        rows = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber>0", (group_list_id,))
        return len(rows) > 0

    @classmethod
    def _base_id(cls, group_list_id):
        row = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0 ORDER BY id LIMIT 1",
            (group_list_id,))
        return row["id"] if row else None

    @classmethod
    def _cleanup_bases(cls, group_list_id):
        """Оставляет одну активную базу (0), перенося в неё студентов."""
        bases = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0 ORDER BY id", (group_list_id,))
        if len(bases) <= 1:
            return
        keep = bases[0]["id"]
        with db_session() as conn:
            for b in bases[1:]:
                conn.execute(
                    "UPDATE dct_student SET update_date=?, subgroup_id=? "
                    "WHERE subgroup_id=? AND deleted=0",
                    (now_str(), keep, b["id"]))
                conn.execute(
                    "UPDATE dct_group SET update_date=?, deleted=1 "
                    "WHERE id=?", (now_str(), b["id"]))

    @classmethod
    def _ensure_base(cls, group_list_id):
        """Убедиться, что у группы есть активная база (0)."""
        bases = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0", (group_list_id,))
        if bases:
            cls._cleanup_bases(group_list_id)
            return
        # Пытаемся восстановить удалённую базу или создать новую
        cls.create(group_list_id, 0)

    @classmethod
    def enable_split(cls, group_list_id):
        """Включить разделение по подгруппам (создать/восстановить №1)."""
        cls._ensure_base(group_list_id)
        existing = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=1", (group_list_id,))
        if existing:
            return
        cls.create(group_list_id, 1)

    @classmethod
    def disable_split(cls, group_list_id):
        """Снять галочку «разделить по подгруппам»."""
        rows = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber>0", (group_list_id,))
        if len(rows) == 0:
            cls._ensure_base(group_list_id)
            return
        if len(rows) > 1:
            raise ValidationError(
                "Нельзя снять галочку: сначала удалите лишние подгруппы")
        target = rows[0]["id"]
        base_id = cls._base_id(group_list_id)
        with db_session() as conn:
            if base_id:
                conn.execute(
                    "UPDATE dct_student SET update_date=?, subgroup_id=? "
                    "WHERE subgroup_id=? AND deleted=0",
                    (now_str(), base_id, target))
            conn.execute(
                "UPDATE dct_group SET update_date=?, deleted=1 WHERE id=?",
                (now_str(), target))
        cls._ensure_base(group_list_id)

    @classmethod
    def add_subgroup(cls, group_list_id):
        row = fetch_one(
            "SELECT MAX(subgroupNumber) AS m FROM dct_group "
            "WHERE group_id=? AND deleted=0 AND subgroupNumber>0",
            (group_list_id,))
        new_num = (row["m"] or 0) + 1
        return cls.create(group_list_id, new_num)

    @classmethod
    def delete_subgroup(cls, subgroup_id):
        sub = cls.get(subgroup_id)
        if not sub or sub["subgroupNumber"] == 0:
            return
        group_id = sub["group_id"]

        with db_session() as conn:
            if sub["subgroupNumber"] == 1:
                # 1 -> 0: студенты из базы переезжают в №1, затем база удаляется
                base = conn.execute(
                    "SELECT id FROM dct_group WHERE group_id=? "
                    "AND deleted=0 AND subgroupNumber=0 "
                    "ORDER BY id LIMIT 1", (group_id,)).fetchone()
                if base and base["id"] != subgroup_id:
                    conn.execute(
                        "UPDATE dct_student SET update_date=?, subgroup_id=? "
                        "WHERE subgroup_id=? AND deleted=0",
                        (now_str(), subgroup_id, base["id"]))
                    conn.execute(
                        "UPDATE dct_group SET update_date=?, deleted=1 "
                        "WHERE id=?", (now_str(), base["id"]))
                conn.execute(
                    "UPDATE dct_group SET update_date=?, subgroupNumber=0 "
                    "WHERE id=?", (now_str(), subgroup_id))
            else:
                # Переносим студентов в другую подгруппу или в базу
                other = conn.execute(
                    "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
                    "AND subgroupNumber>0 AND id!=? "
                    "ORDER BY subgroupNumber LIMIT 1",
                    (group_id, subgroup_id)).fetchone()
                if other:
                    target = other["id"]
                else:
                    base = conn.execute(
                        "SELECT id FROM dct_group WHERE group_id=? "
                        "AND deleted=0 AND subgroupNumber=0 "
                        "ORDER BY id LIMIT 1", (group_id,)).fetchone()
                    target = base["id"] if base else None
                if target:
                    conn.execute(
                        "UPDATE dct_student SET update_date=?, subgroup_id=? "
                        "WHERE subgroup_id=? AND deleted=0",
                        (now_str(), target, subgroup_id))
                conn.execute(
                    "UPDATE dct_group SET update_date=?, deleted=1 "
                    "WHERE id=?", (now_str(), subgroup_id))

        cls._cleanup_bases(group_id)
        remaining = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber>0", (group_id,))
        if not remaining:
            cls._ensure_base(group_id)


# -------------------- Дисциплины --------------------
class DiscRepo(BaseRepo):
    TABLE = "dct_disc"

    @classmethod
    def create(cls, discName, stageYear=1, note="",
               gradeType=GRADE_TYPE_NUMERIC):
        deleted = fetch_one(
            "SELECT id FROM dct_disc WHERE discName=? AND deleted=1 "
            "ORDER BY id LIMIT 1", (discName,))
        if deleted:
            execute(
                "UPDATE dct_disc SET update_date=?, deleted=0, "
                "stageYear=?, gradeType=?, note=? WHERE id=?",
                (now_str(), stageYear, gradeType, note, deleted["id"]))
            return deleted["id"]
        if _is_taken(cls.TABLE, "discName", discName):
            raise ValidationError(f"Дисциплина «{discName}» уже существует")
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, discName, stageYear, gradeType, note) "
            "VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), discName, stageYear, gradeType, note))

    @classmethod
    def update(cls, id_, discName, stageYear=1, note="",
               gradeType=GRADE_TYPE_NUMERIC):
        if _is_taken(cls.TABLE, "discName", discName, exclude_id=id_):
            raise ValidationError(f"Дисциплина «{discName}» уже существует")
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, discName=?, "
            "stageYear=?, gradeType=?, note=? WHERE id=?",
            (now_str(), discName, stageYear, gradeType, note, id_))


# -------------------- Работы --------------------
class WorkRepo(BaseRepo):
    TABLE = "dct_work"

    @classmethod
    def by_disc(cls, disc_id):
        return fetch(
            "SELECT * FROM dct_work WHERE disc_id=? AND deleted=0 "
            "ORDER BY id", (disc_id,))

    @classmethod
    def create(cls, disc_id, workName, workDescription="", note=""):
        deleted = fetch_one(
            "SELECT id FROM dct_work WHERE disc_id=? AND workName=? "
            "AND deleted=1 ORDER BY id LIMIT 1", (disc_id, workName))
        if deleted:
            execute(
                "UPDATE dct_work SET update_date=?, deleted=0, "
                "workDescription=?, note=? WHERE id=?",
                (now_str(), workDescription, note, deleted["id"]))
            return deleted["id"]
        if _is_taken(cls.TABLE, "workName", workName,
                     extra_where="disc_id=?", extra_params=(disc_id,)):
            raise ValidationError(
                f"Работа «{workName}» уже есть в этой дисциплине")
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, disc_id, "
            "workName, workDescription, note) VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), disc_id, workName, workDescription, note))

    @classmethod
    def update(cls, id_, disc_id, workName, workDescription="", note=""):
        if _is_taken(cls.TABLE, "workName", workName, exclude_id=id_,
                     extra_where="disc_id=?", extra_params=(disc_id,)):
            raise ValidationError(
                f"Работа «{workName}» уже есть в этой дисциплине")
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, disc_id=?, workName=?, "
            "workDescription=?, note=? WHERE id=?",
            (now_str(), disc_id, workName, workDescription, note, id_))


# -------------------- Студенты --------------------
class StudentRepo(BaseRepo):
    TABLE = "dct_student"

    @classmethod
    def all_full(cls):
        return fetch(
            """
            SELECT s.*,
                   gl.groupName, gl.startYear, gl.isFull,
                   gl.id AS group_list_id,
                   COALESCE(dg.id, 0) AS subgroup_id_active,
                   COALESCE(dg.subgroupNumber, 0) AS subgroupNumber
            FROM dct_student s
            JOIN dct_groupList gl ON gl.id = s.group_id
            LEFT JOIN dct_group dg ON dg.id = s.subgroup_id
                 AND dg.deleted=0
            WHERE s.deleted=0 AND gl.deleted=0
            ORDER BY s.family, s.name
            """)

    @classmethod
    def by_subgroup(cls, subgroup_id):
        if not subgroup_id:
            return []
        return fetch(
            "SELECT * FROM dct_student WHERE subgroup_id=? AND deleted=0 "
            "ORDER BY family, name", (subgroup_id,))

    @classmethod
    def by_group(cls, group_id):
        return fetch(
            "SELECT * FROM dct_student WHERE group_id=? AND deleted=0 "
            "ORDER BY family, name", (group_id,))

    @classmethod
    def _resolve_subgroup(cls, group_id, subgroup_id):
        """Если subgroup_id не задан/0 — вернуть id базы группы."""
        if subgroup_id:
            return subgroup_id
        row = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0 ORDER BY id LIMIT 1", (group_id,))
        return row["id"] if row else 0

    @classmethod
    def create(cls, family, name, group_id, subgroup_id=None, sename="",
               budgetForm=1, vkLink="", gitLink="", note=""):
        subgroup_id = cls._resolve_subgroup(group_id, subgroup_id)
        deleted = fetch_one(
            "SELECT id FROM dct_student WHERE family=? AND name=? "
            "AND COALESCE(sename,'')=COALESCE(?,'') AND group_id=? "
            "AND deleted=1 ORDER BY id LIMIT 1",
            (family, name, sename, group_id))
        if deleted:
            execute(
                "UPDATE dct_student SET update_date=?, deleted=0, "
                "subgroup_id=?, budgetForm=?, vkLink=?, gitLink=?, note=? "
                "WHERE id=?",
                (now_str(), subgroup_id, int(budgetForm), vkLink, gitLink,
                 note, deleted["id"]))
            return deleted["id"]
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, family, name, "
            "sename, group_id, subgroup_id, budgetForm, vkLink, gitLink, "
            "note) VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now_str(), family, name, sename, group_id, subgroup_id,
             int(budgetForm), vkLink, gitLink, note))

    @classmethod
    def update(cls, id_, family, name, group_id, subgroup_id=None,
               sename="", budgetForm=1, vkLink="", gitLink="", note=""):
        subgroup_id = cls._resolve_subgroup(group_id, subgroup_id)
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, family=?, name=?, "
            "sename=?, group_id=?, subgroup_id=?, budgetForm=?, "
            "vkLink=?, gitLink=?, note=? WHERE id=?",
            (now_str(), family, name, sename, group_id, subgroup_id,
             int(budgetForm), vkLink, gitLink, note, id_))


# -------------------- Успеваемость --------------------
BASE_RECORDS_QUERY = """
SELECT e.id                     AS id,
       e.grad                   AS grad,
       e.dateGrad               AS date_grad,
       e.note                   AS note,
       s.id                     AS student_id,
       s.family || ' ' || s.name
           || COALESCE(' ' || s.sename, '')  AS student_fio,
       gl.id                    AS group_list_id,
       gl.groupName             AS group_name,
       gl.startYear             AS start_year,
       COALESCE(dg.id, 0)       AS subgroup_id,
       COALESCE(dg.subgroupNumber, 0) AS subgroup_num,
       d.id                     AS disc_id,
       d.discName               AS disc_name,
       d.gradeType              AS grade_type,
       w.id                     AS work_id,
       w.workName               AS work_name
FROM education_process e
JOIN dct_student s   ON s.id  = e.student_id
JOIN dct_groupList gl ON gl.id = s.group_id
LEFT JOIN dct_group dg ON dg.id = s.subgroup_id AND dg.deleted=0
JOIN dct_work w      ON w.id  = e.work_id
JOIN dct_disc d      ON d.id  = w.disc_id
WHERE e.deleted=0 AND s.deleted=0 AND gl.deleted=0
  AND w.deleted=0 AND d.deleted=0
"""


class EduRepo(BaseRepo):
    TABLE = "education_process"

    @classmethod
    def all_joined(cls):
        return fetch(BASE_RECORDS_QUERY
                     + " ORDER BY e.dateGrad DESC, e.id DESC")

    @classmethod
    def get_joined(cls, id_):
        return fetch_one(BASE_RECORDS_QUERY + " AND e.id=?", (id_,))

    @classmethod
    def find(cls, student_id, work_id):
        return fetch_one(
            f"SELECT * FROM {cls.TABLE} "
            "WHERE student_id=? AND work_id=? AND deleted=0",
            (student_id, work_id))

    @classmethod
    def create(cls, student_id, work_id, grad=None,
               dateGrad=None, note=""):
        deleted = fetch_one(
            "SELECT id FROM education_process WHERE student_id=? "
            "AND work_id=? AND deleted=1 ORDER BY id LIMIT 1",
            (student_id, work_id))
        if deleted:
            execute(
                "UPDATE education_process SET update_date=?, deleted=0, "
                "grad=?, dateGrad=?, note=? WHERE id=?",
                (now_str(), grad, dateGrad, note, deleted["id"]))
            return deleted["id"]
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, student_id, "
            "work_id, grad, dateGrad, note) VALUES (?, 0, ?, ?, ?, ?, ?)",
            (now_str(), student_id, work_id, grad, dateGrad, note))

    @classmethod
    def update(cls, id_, student_id, work_id, grad=None,
               dateGrad=None, note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, student_id=?, "
            "work_id=?, grad=?, dateGrad=?, note=? WHERE id=?",
            (now_str(), student_id, work_id, grad, dateGrad, note, id_))


# -------------------- Отчёты --------------------
class ReportRepo:
    """Запросы для отчётов. Вынесены из UI в репозиторий (п. 2.3)."""

    @staticmethod
    def group_students(group_id):
        return fetch(
            "SELECT s.id, s.family || ' ' || s.name "
            "|| COALESCE(' ' || s.sename, '') AS fio "
            "FROM dct_student s "
            "WHERE s.group_id=? AND s.deleted=0 "
            "ORDER BY s.family, s.name", (group_id,))

    @staticmethod
    def works_for_disc(disc_id=None):
        """Работы одной дисциплины или всех дисциплин."""
        if disc_id:
            return fetch(
                "SELECT w.id, w.workName, w.disc_id, d.discName, "
                "       d.gradeType "
                "FROM dct_work w "
                "JOIN dct_disc d ON d.id=w.disc_id "
                "WHERE w.disc_id=? AND w.deleted=0 AND d.deleted=0 "
                "ORDER BY w.id", (disc_id,))
        return fetch(
            "SELECT w.id, w.workName, w.disc_id, d.discName, d.gradeType "
            "FROM dct_work w "
            "JOIN dct_disc d ON d.id=w.disc_id "
            "WHERE w.deleted=0 AND d.deleted=0 "
            "ORDER BY d.discName, w.id")

    @staticmethod
    def marks_for_group(group_id, disc_id=None):
        """Словарь (student_id, work_id) -> grad."""
        if disc_id:
            rows = fetch(
                "SELECT e.student_id, e.work_id, e.grad "
                "FROM education_process e "
                "JOIN dct_work w ON w.id=e.work_id "
                "WHERE e.deleted=0 AND w.deleted=0 AND w.disc_id=? "
                "AND e.student_id IN (SELECT id FROM dct_student "
                "WHERE group_id=? AND deleted=0)",
                (disc_id, group_id))
        else:
            rows = fetch(
                "SELECT e.student_id, e.work_id, e.grad "
                "FROM education_process e "
                "WHERE e.deleted=0 AND e.student_id IN "
                "(SELECT id FROM dct_student "
                "WHERE group_id=? AND deleted=0)",
                (group_id,))
        return {(r["student_id"], r["work_id"]): r["grad"] for r in rows}

    @staticmethod
    def group_summary(group_id, disc_id):
        """Возвращает (студенты, словарь student_id->[оценки], всего_работ)."""
        works = fetch(
            "SELECT id FROM dct_work WHERE disc_id=? AND deleted=0",
            (disc_id,))
        total = len(works)
        if total == 0:
            return [], {}, 0

        marks = fetch(
            "SELECT e.student_id, e.grad "
            "FROM education_process e "
            "JOIN dct_work w ON w.id=e.work_id "
            "JOIN dct_student s ON s.id=e.student_id "
            "WHERE s.group_id=? AND s.deleted=0 "
            "AND e.deleted=0 AND w.deleted=0 AND w.disc_id=?",
            (group_id, disc_id))

        by_student = {}
        for m in marks:
            by_student.setdefault(m["student_id"], []).append(m["grad"])

        students = fetch(
            "SELECT s.id, s.family || ' ' || s.name "
            "|| COALESCE(' ' || s.sename, '') AS fio "
            "FROM dct_student s "
            "WHERE s.group_id=? AND s.deleted=0 "
            "ORDER BY s.family, s.name", (group_id,))

        return students, by_student, total


def avg_numeric(grades):
    """Средний балл только по числовым оценкам (2–5)."""
    numeric = [g for g in grades if g in (2, 3, 4, 5)]
    if not numeric:
        return None
    return sum(numeric) / len(numeric)