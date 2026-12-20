"""Репозитории: CRUD-операции над сущностями базы."""
from database import db_session, execute, fetch, fetch_one, now_str
from constants import ACHIEVEMENT_BONUS, MAX_GRADE, MIN_GRADE


class ValidationError(Exception):
    """Ошибка валидации данных из бизнес-логики."""
    pass


def group_label(name, subgroup_num):
    """Человекочитаемое имя группы с подгруппой."""
    return name if not subgroup_num else f"{name}/{subgroup_num}"


def effective_grade(grad, has_achievement):
    """Эффективная оценка с учётом бонуса за достижение."""
    if grad is None:
        return None
    if has_achievement:
        return min(MAX_GRADE, grad + ACHIEVEMENT_BONUS)
    return grad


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

        if _is_taken(cls.TABLE, "groupName", groupName):
            raise ValidationError(f"Группа «{groupName}» уже существует")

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
        active = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? "
            "AND subgroupNumber=? AND deleted=0",
            (group_id, subgroupNumber))
        if active:
            raise ValidationError(
                f"У группы уже есть подгруппа с номером {subgroupNumber}")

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
        bases = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0", (group_list_id,))
        if bases:
            cls._cleanup_bases(group_list_id)
            return
        cls.create(group_list_id, 0)

    @classmethod
    def enable_split(cls, group_list_id):
        cls._ensure_base(group_list_id)
        existing = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=1", (group_list_id,))
        if existing:
            return
        cls.create(group_list_id, 1)

    @classmethod
    def disable_split(cls, group_list_id):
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
    def create(cls, discName, stageYear=1, note=""):
        deleted = fetch_one(
            "SELECT id FROM dct_disc WHERE discName=? AND deleted=1 "
            "ORDER BY id LIMIT 1", (discName,))
        if deleted:
            execute(
                "UPDATE dct_disc SET update_date=?, deleted=0, "
                "stageYear=?, note=? WHERE id=?",
                (now_str(), stageYear, note, deleted["id"]))
            return deleted["id"]
        if _is_taken(cls.TABLE, "discName", discName):
            raise ValidationError(f"Дисциплина «{discName}» уже существует")
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, discName, stageYear, note) "
            "VALUES (?, 0, ?, ?, ?)",
            (now_str(), discName, stageYear, note))

    @classmethod
    def update(cls, id_, discName, stageYear=1, note=""):
        if _is_taken(cls.TABLE, "discName", discName, exclude_id=id_):
            raise ValidationError(f"Дисциплина «{discName}» уже существует")
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, discName=?, "
            "stageYear=?, note=? WHERE id=?",
            (now_str(), discName, stageYear, note, id_))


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
                   COALESCE(dg.subgroupNumber, 0) AS subgroupNumber,
                   COALESCE((SELECT COUNT(*) FROM education_process e
                             WHERE e.student_id=s.id AND e.deleted=0
                               AND e.has_achievement=1), 0) AS ach_count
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
       e.has_achievement        AS has_achievement,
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
    def create(cls, student_id, work_id, grad=None, has_achievement=0,
               dateGrad=None, note=""):
        if grad is not None and not (MIN_GRADE <= grad <= MAX_GRADE):
            raise ValidationError(
                f"Оценка должна быть в диапазоне {MIN_GRADE}..{MAX_GRADE}")
        with db_session() as conn:
            deleted = conn.execute(
                "SELECT id FROM education_process WHERE student_id=? "
                "AND work_id=? AND deleted=1 ORDER BY id LIMIT 1",
                (student_id, work_id)).fetchone()
            if deleted:
                conn.execute(
                    "UPDATE education_process SET update_date=?, "
                    "deleted=0, grad=?, has_achievement=?, "
                    "dateGrad=?, note=? WHERE id=?",
                    (now_str(), grad, int(has_achievement), dateGrad,
                     note, deleted["id"]))
                return deleted["id"]
            cur = conn.execute(
                f"INSERT INTO {cls.TABLE} (update_date, deleted, "
                "student_id, work_id, grad, has_achievement, "
                "dateGrad, note) VALUES (?, 0, ?, ?, ?, ?, ?, ?)",
                (now_str(), student_id, work_id, grad,
                 int(has_achievement), dateGrad, note))
            return cur.lastrowid

    @classmethod
    def update(cls, id_, student_id, work_id, grad=None,
               has_achievement=0, dateGrad=None, note=""):
        if grad is not None and not (MIN_GRADE <= grad <= MAX_GRADE):
            raise ValidationError(
                f"Оценка должна быть в диапазоне {MIN_GRADE}..{MAX_GRADE}")
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, student_id=?, "
            "work_id=?, grad=?, has_achievement=?, dateGrad=?, note=? "
            "WHERE id=?",
            (now_str(), student_id, work_id, grad, int(has_achievement),
             dateGrad, note, id_))


# -------------------- Отчёты --------------------
class ReportRepo:
    """Запросы для отчётов.

    Все запросы исключают soft-deleted сущности:
    education_process, dct_student, dct_groupList, dct_group,
    dct_work, dct_disc.
    """

    @staticmethod
    def _works_query(disc_ids=None):
        base = (
            "SELECT w.id, w.workName, w.disc_id, d.discName "
            "FROM dct_work w "
            "JOIN dct_disc d ON d.id=w.disc_id "
            "WHERE w.deleted=0 AND d.deleted=0 ")
        if disc_ids:
            ph = ",".join("?" for _ in disc_ids)
            return base + f"AND w.disc_id IN ({ph}) ORDER BY d.discName, w.id", \
                   tuple(disc_ids)
        return base + "ORDER BY d.discName, w.id", ()

    @staticmethod
    def works_for_discs(disc_ids):
        if not disc_ids:
            return []
        sql, params = ReportRepo._works_query(disc_ids)
        return fetch(sql, params)

    @staticmethod
    def works_all():
        sql, params = ReportRepo._works_query(None)
        return fetch(sql, params)

    @staticmethod
    def group_students(group_id):
        return fetch(
            """
            SELECT s.id,
                   s.family || ' ' || s.name
                       || COALESCE(' ' || s.sename, '') AS fio
            FROM dct_student s
            WHERE s.group_id=? AND s.deleted=0
            ORDER BY s.family, s.name
            """, (group_id,))

    @staticmethod
    def marks_for_group(group_id, disc_ids=None):
        """Возвращает {(student_id, work_id): (grad, has_achievement)}.

        Все удалённые сущности исключены (e, s, w, d).
        """
        base = (
            "SELECT e.student_id, e.work_id, e.grad, e.has_achievement "
            "FROM education_process e "
            "JOIN dct_work w ON w.id=e.work_id "
            "JOIN dct_disc d ON d.id=w.disc_id "
            "WHERE e.deleted=0 AND w.deleted=0 AND d.deleted=0 "
            "  AND e.student_id IN "
            "  (SELECT id FROM dct_student "
            "   WHERE group_id=? AND deleted=0) ")
        params = [group_id]
        if disc_ids:
            ph = ",".join("?" for _ in disc_ids)
            base += f"AND w.disc_id IN ({ph}) "
            params.extend(disc_ids)
        rows = fetch(base, tuple(params))
        return {
            (r["student_id"], r["work_id"]):
                (r["grad"], r["has_achievement"])
            for r in rows
        }

    @staticmethod
    def stream_students(start_year, is_full):
        return fetch(
            """
            SELECT s.id,
                   s.family || ' ' || s.name
                       || COALESCE(' ' || s.sename, '') AS fio,
                   gl.groupName
            FROM dct_student s
            JOIN dct_groupList gl ON gl.id = s.group_id
            WHERE s.deleted=0 AND gl.deleted=0
              AND gl.startYear=? AND gl.isFull=?
            ORDER BY gl.groupName, s.family, s.name
            """, (start_year, int(is_full)))

    @staticmethod
    def marks_for_stream(start_year, is_full, disc_ids=None):
        """{(student_id, work_id): (grad, has_achievement)}."""
        base = (
            "SELECT e.student_id, e.work_id, e.grad, e.has_achievement "
            "FROM education_process e "
            "JOIN dct_student s ON s.id=e.student_id "
            "JOIN dct_groupList gl ON gl.id=s.group_id "
            "JOIN dct_work w ON w.id=e.work_id "
            "JOIN dct_disc d ON d.id=w.disc_id "
            "WHERE e.deleted=0 AND s.deleted=0 AND gl.deleted=0 "
            "  AND w.deleted=0 AND d.deleted=0 "
            "  AND gl.startYear=? AND gl.isFull=? ")
        params = [start_year, int(is_full)]
        if disc_ids:
            ph = ",".join("?" for _ in disc_ids)
            base += f"AND w.disc_id IN ({ph}) "
            params.extend(disc_ids)
        rows = fetch(base, tuple(params))
        return {
            (r["student_id"], r["work_id"]):
                (r["grad"], r["has_achievement"])
            for r in rows
        }

    @staticmethod
    def disciplines_for_group(group_id):
        """Дисциплины, по которым есть сдачи у студентов группы."""
        return fetch(
            """
            SELECT DISTINCT d.id, d.discName
            FROM dct_disc d
            JOIN dct_work w ON w.disc_id=d.id
            JOIN education_process e ON e.work_id=w.id
            JOIN dct_student s ON s.id=e.student_id
            WHERE d.deleted=0 AND w.deleted=0
              AND e.deleted=0 AND s.deleted=0
              AND e.grad IS NOT NULL
              AND s.group_id=?
            ORDER BY d.discName
            """, (group_id,))

    @staticmethod
    def disciplines_for_stream(start_year, is_full):
        return fetch(
            """
            SELECT DISTINCT d.id, d.discName
            FROM dct_disc d
            JOIN dct_work w ON w.disc_id=d.id
            JOIN education_process e ON e.work_id=w.id
            JOIN dct_student s ON s.id=e.student_id
            JOIN dct_groupList gl ON gl.id=s.group_id
            WHERE d.deleted=0 AND w.deleted=0
              AND e.deleted=0 AND s.deleted=0 AND gl.deleted=0
              AND e.grad IS NOT NULL
              AND gl.startYear=? AND gl.isFull=?
            ORDER BY d.discName
            """, (start_year, int(is_full)))