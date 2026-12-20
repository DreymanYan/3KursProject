"""Репозитории — CRUD-операции над сущностями БД."""
from database import execute, fetch, fetch_one, now_str

GRADE_TO_LABEL = {5: "5", 4: "4", 3: "3", 2: "2", 1: "Зачёт", 0: "Незачёт"}
GRADE_LABELS = ["5", "4", "3", "2", "Зачёт", "Незачёт"]
GRADE_LABEL_TO_CODE = {"5": 5, "4": 4, "3": 3, "2": 2,
                       "Зачёт": 1, "Незачёт": 0}


def group_label(name: str, subgroup_num: int) -> str:
    return name if not subgroup_num else f"{name}/{subgroup_num}"


def _is_taken(table, column, value, exclude_id=None, extra_where="",
              extra_params=()):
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
    def all(cls, order_by: str = "id") -> list:
        return fetch(
            f"SELECT * FROM {cls.TABLE} WHERE deleted=0 ORDER BY {order_by}")

    @classmethod
    def get(cls, id_):
        return fetch_one(f"SELECT * FROM {cls.TABLE} WHERE id=?", (id_,))

    @classmethod
    def soft_delete(cls, id_) -> None:
        execute(
            f"UPDATE {cls.TABLE} SET deleted=1, update_date=? WHERE id=?",
            (now_str(), id_))


# -------------------- Группы (список) --------------------
class GroupListRepo(BaseRepo):
    TABLE = "dct_groupList"

    @classmethod
    def create(cls, groupName, startYear, isFull=1, note=""):
        if _is_taken(cls.TABLE, "groupName", groupName):
            raise ValueError(f"Группа «{groupName}» уже существует")
        gl_id = execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, groupName, startYear, isFull, note) "
            "VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), groupName, startYear, int(isFull), note))
        GroupRepo.create(gl_id, 0)
        return gl_id

    @classmethod
    def update(cls, id_, groupName, startYear, isFull=1, note=""):
        if _is_taken(cls.TABLE, "groupName", groupName, exclude_id=id_):
            raise ValueError(f"Группа «{groupName}» уже существует")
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
    def all_full(cls) -> list:
        return fetch(
            """
            SELECT g.*, gl.groupName, gl.startYear, gl.isFull
            FROM dct_group g
            JOIN dct_groupList gl ON gl.id = g.group_id
            WHERE g.deleted=0 AND gl.deleted=0
            ORDER BY gl.groupName, g.subgroupNumber
            """)

    @classmethod
    def create(cls, group_id, subgroupNumber):
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, group_id, subgroupNumber) "
            "VALUES (?, 0, ?, ?)",
            (now_str(), group_id, subgroupNumber))

    @classmethod
    def is_split(cls, group_list_id: int) -> bool:
        rows = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber>0", (group_list_id,))
        return len(rows) > 0

    @classmethod
    def _ensure_base(cls, group_list_id: int) -> None:
        """Гарантирует наличие активной базовой записи (subgroupNumber=0)."""
        bases = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0", (group_list_id,))
        if not bases:
            cls.create(group_list_id, 0)

    @classmethod
    def _cleanup_bases(cls, group_list_id: int) -> None:
        """Удаляет базовые записи (0), если есть подгруппы (>0)."""
        subs = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber>0", (group_list_id,))
        if not subs:
            return
        bases = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0", (group_list_id,))
        for b in bases:
            execute(
                "UPDATE dct_group SET update_date=?, deleted=1 WHERE id=?",
                (now_str(), b["id"]))

    @classmethod
    def enable_split(cls, group_list_id: int) -> None:
        base = fetch_one(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0 ORDER BY id LIMIT 1", (group_list_id,))
        if base:
            execute(
                "UPDATE dct_group SET update_date=?, subgroupNumber=1 "
                "WHERE id=?", (now_str(), base["id"]))
            extras = fetch(
                "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
                "AND subgroupNumber=0", (group_list_id,))
            for e in extras:
                execute(
                    "UPDATE dct_group SET update_date=?, deleted=1 "
                    "WHERE id=?", (now_str(), e["id"]))
        else:
            cls.create(group_list_id, 1)

    @classmethod
    def disable_split(cls, group_list_id: int) -> None:
        rows = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber>0", (group_list_id,))
        if len(rows) == 0:
            cls._ensure_base(group_list_id)
            return
        if len(rows) > 1:
            raise ValueError(
                "Нельзя снять галочку: сначала удалите лишние подгруппы")
        target_id = rows[0]["id"]
        bases = fetch(
            "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
            "AND subgroupNumber=0", (group_list_id,))
        for b in bases:
            execute(
                "UPDATE dct_group SET update_date=?, deleted=1 WHERE id=?",
                (now_str(), b["id"]))
        execute(
            "UPDATE dct_group SET update_date=?, subgroupNumber=0 "
            "WHERE id=?", (now_str(), target_id))
        execute(
            "UPDATE dct_student SET update_date=?, subgroup_id=0 "
            "WHERE subgroup_id=? AND deleted=0", (now_str(), target_id))

    @classmethod
    def add_subgroup(cls, group_list_id: int) -> int:
        row = fetch_one(
            "SELECT MAX(subgroupNumber) AS m FROM dct_group "
            "WHERE group_id=? AND deleted=0", (group_list_id,))
        return cls.create(group_list_id, (row["m"] or 0) + 1)

    @classmethod
    def delete_subgroup(cls, subgroup_id: int) -> None:
        sub = cls.get(subgroup_id)
        if not sub or sub["subgroupNumber"] == 0:
            return
        group_id = sub["group_id"]

        if sub["subgroupNumber"] == 1:
            execute(
                "UPDATE dct_group SET update_date=?, subgroupNumber=0 "
                "WHERE id=?", (now_str(), subgroup_id))
            execute(
                "UPDATE dct_student SET update_date=?, subgroup_id=0 "
                "WHERE subgroup_id=? AND deleted=0",
                (now_str(), subgroup_id))
            cls._cleanup_bases(group_id)
        else:
            others = fetch(
                "SELECT id FROM dct_group WHERE group_id=? AND deleted=0 "
                "AND subgroupNumber>0 AND id!=? "
                "ORDER BY subgroupNumber LIMIT 1",
                (group_id, subgroup_id))
            target_id = others[0]["id"] if others else 0
            execute(
                "UPDATE dct_student SET update_date=?, subgroup_id=? "
                "WHERE subgroup_id=? AND deleted=0",
                (now_str(), target_id, subgroup_id))
            execute(
                "UPDATE dct_group SET update_date=?, deleted=1 WHERE id=?",
                (now_str(), subgroup_id))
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
        if _is_taken(cls.TABLE, "discName", discName):
            raise ValueError(f"Дисциплина «{discName}» уже существует")
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, discName, stageYear, note) "
            "VALUES (?, 0, ?, ?, ?)",
            (now_str(), discName, stageYear, note))

    @classmethod
    def update(cls, id_, discName, stageYear=1, note=""):
        if _is_taken(cls.TABLE, "discName", discName, exclude_id=id_):
            raise ValueError(f"Дисциплина «{discName}» уже существует")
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
        if _is_taken(cls.TABLE, "workName", workName,
                     extra_where="disc_id=?", extra_params=(disc_id,)):
            raise ValueError(
                f"Работа «{workName}» уже есть в этой дисциплине")
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, disc_id, "
            "workName, workDescription, note) VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), disc_id, workName, workDescription, note))

    @classmethod
    def update(cls, id_, disc_id, workName, workDescription="", note=""):
        if _is_taken(cls.TABLE, "workName", workName, exclude_id=id_,
                     extra_where="disc_id=?", extra_params=(disc_id,)):
            raise ValueError(
                f"Работа «{workName}» уже есть в этой дисциплине")
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, disc_id=?, workName=?, "
            "workDescription=?, note=? WHERE id=?",
            (now_str(), disc_id, workName, workDescription, note, id_))


# -------------------- Студенты --------------------
class StudentRepo(BaseRepo):
    TABLE = "dct_student"

    @classmethod
    def all_full(cls) -> list:
        return fetch(
            """
            SELECT s.*,
                   gl.groupName, gl.startYear, gl.isFull,
                   gl.id AS group_list_id,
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
        sub = fetch_one("SELECT * FROM dct_group WHERE id=?", (subgroup_id,))
        if not sub:
            return []
        if sub["subgroupNumber"] == 0:
            return fetch(
                "SELECT * FROM dct_student WHERE group_id=? "
                "AND subgroup_id=0 AND deleted=0 ORDER BY family, name",
                (sub["group_id"],))
        return fetch(
            "SELECT * FROM dct_student WHERE subgroup_id=? AND deleted=0 "
            "ORDER BY family, name", (subgroup_id,))

    @classmethod
    def by_group(cls, group_id):
        return fetch(
            "SELECT * FROM dct_student WHERE group_id=? AND deleted=0 "
            "ORDER BY family, name", (group_id,))

    @classmethod
    def create(cls, family, name, group_id, subgroup_id=0, sename="",
               budgetForm=1, vkLink="", gitLink="", note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, family, name, "
            "sename, group_id, subgroup_id, budgetForm, vkLink, gitLink, "
            "note) VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now_str(), family, name, sename, group_id, subgroup_id,
             int(budgetForm), vkLink, gitLink, note))

    @classmethod
    def update(cls, id_, family, name, group_id, subgroup_id=0, sename="",
               budgetForm=1, vkLink="", gitLink="", note=""):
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
       w.id                     AS work_id,
       w.workName               AS work_name
FROM educationProcces e
JOIN dct_student s   ON s.id  = e.student_id
JOIN dct_groupList gl ON gl.id = s.group_id
LEFT JOIN dct_group dg ON dg.id = s.subgroup_id AND dg.deleted=0
JOIN dct_work w      ON w.id  = e.work_id
JOIN dct_disc d      ON d.id  = w.disc_id
WHERE e.deleted=0 AND s.deleted=0 AND gl.deleted=0
  AND w.deleted=0 AND d.deleted=0
"""


class EduRepo(BaseRepo):
    TABLE = "educationProcces"

    @classmethod
    def all_joined(cls) -> list:
        return fetch(BASE_RECORDS_QUERY
                     + " ORDER BY e.dateGrad DESC, e.id DESC")

    @classmethod
    def find(cls, student_id, work_id):
        return fetch_one(
            f"SELECT * FROM {cls.TABLE} "
            "WHERE student_id=? AND work_id=? AND deleted=0",
            (student_id, work_id))

    @classmethod
    def create(cls, student_id, work_id, grad=None, dateGrad=None, note=""):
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