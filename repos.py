"""Репозитории — CRUD-операции над сущностями БД."""
from database import execute, fetch, fetch_one, now_str

GRADE_TO_LABEL = {5: "5", 4: "4", 3: "3", 2: "2", 1: "Зачёт", 0: "Незачёт"}
GRADE_LABELS = ["5", "4", "3", "2", "Зачёт", "Незачёт"]
GRADE_LABEL_TO_CODE = {"5": 5, "4": 4, "3": 3, "2": 2,
                       "Зачёт": 1, "Незачёт": 0}


def group_label(name: str, subgroup_num: int) -> str:
    return name if subgroup_num == 0 else f"{name}/{subgroup_num}"


class BaseRepo:
    TABLE = ""

    @classmethod
    def all(cls, order_by: str = "id") -> list:
        return fetch(
            f"SELECT * FROM {cls.TABLE} WHERE deleted = 0 ORDER BY {order_by}"
        )

    @classmethod
    def get(cls, id_):
        return fetch_one(
            f"SELECT * FROM {cls.TABLE} WHERE id = ?", (id_,)
        )

    @classmethod
    def soft_delete(cls, id_) -> None:
        execute(
            f"UPDATE {cls.TABLE} SET deleted = 1, update_date = ? WHERE id = ?",
            (now_str(), id_),
        )


# -------------------- groupList --------------------
class GroupListRepo(BaseRepo):
    TABLE = "dct_groupList"

    @classmethod
    def create(cls, groupName, startYear, isFull=1, note=""):
        gl_id = execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, groupName, startYear, isFull, note) "
            "VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), groupName, startYear, int(isFull), note),
        )
        # Сразу создаём базовую запись dct_group с subgroupNumber = 0
        GroupRepo.create(gl_id, 0)
        return gl_id

    @classmethod
    def update(cls, id_, groupName, startYear, isFull=1, note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, groupName=?, "
            "startYear=?, isFull=?, note=? WHERE id=?",
            (now_str(), groupName, startYear, int(isFull), note, id_),
        )


# -------------------- group (подгруппы) --------------------
class GroupRepo(BaseRepo):
    TABLE = "dct_group"

    @classmethod
    def by_group_list(cls, group_list_id):
        return fetch(
            "SELECT * FROM dct_group "
            "WHERE group_id = ? AND deleted = 0 "
            "ORDER BY subgroupNumber",
            (group_list_id,),
        )

    @classmethod
    def all_full(cls) -> list:
        return fetch(
            """
            SELECT g.*, gl.groupName, gl.startYear, gl.isFull
            FROM dct_group g
            JOIN dct_groupList gl ON gl.id = g.group_id
            WHERE g.deleted = 0 AND gl.deleted = 0
            ORDER BY gl.groupName, g.subgroupNumber
            """
        )

    @classmethod
    def create(cls, group_id, subgroupNumber):
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, group_id, subgroupNumber) "
            "VALUES (?, 0, ?, ?)",
            (now_str(), group_id, subgroupNumber),
        )

    # ---- работа с чекбоксом "Разделить по подгруппам" ----
    @classmethod
    def is_split(cls, group_list_id: int) -> bool:
        rows = cls.by_group_list(group_list_id)
        return any(r["subgroupNumber"] > 0 for r in rows)

    @classmethod
    def enable_split(cls, group_list_id: int) -> None:
        """0 -> 1."""
        execute(
            "UPDATE dct_group SET update_date=?, subgroupNumber=1 "
            "WHERE group_id=? AND subgroupNumber=0 AND deleted=0",
            (now_str(), group_list_id),
        )

    @classmethod
    def disable_split(cls, group_list_id: int) -> None:
        """1 -> 0 (только если ровно одна подгруппа)."""
        rows = fetch(
            "SELECT id FROM dct_group "
            "WHERE group_id=? AND deleted=0 AND subgroupNumber>0",
            (group_list_id,),
        )
        if len(rows) != 1:
            raise ValueError(
                "Нельзя снять галочку: сначала удалите лишние подгруппы"
            )
        execute(
            "UPDATE dct_group SET update_date=?, subgroupNumber=0 WHERE id=?",
            (now_str(), rows[0]["id"]),
        )

    @classmethod
    def add_subgroup(cls, group_list_id: int) -> int:
        row = fetch_one(
            "SELECT MAX(subgroupNumber) AS m FROM dct_group "
            "WHERE group_id=? AND deleted=0",
            (group_list_id,),
        )
        new_num = (row["m"] or 0) + 1
        return cls.create(group_list_id, new_num)

    @classmethod
    def delete_subgroup(cls, subgroup_id: int) -> None:
        sub = cls.get(subgroup_id)
        if not sub:
            return
        if sub["subgroupNumber"] == 1:
            # Не удаляем физически: превращаем в базовую (0)
            execute(
                "UPDATE dct_group SET update_date=?, subgroupNumber=0 "
                "WHERE id=?",
                (now_str(), subgroup_id),
            )
            return
        # Перемещаем студентов в базовую подгруппу
        base = fetch_one(
            "SELECT id FROM dct_group "
            "WHERE group_id=? AND deleted=0 AND subgroupNumber>0 "
            "ORDER BY subgroupNumber LIMIT 1",
            (sub["group_id"],),
        )
        if base:
            execute(
                "UPDATE dct_student SET update_date=?, group_id=? "
                "WHERE group_id=? AND deleted=0",
                (now_str(), base["id"], subgroup_id),
            )
        execute(
            "UPDATE dct_group SET update_date=?, deleted=1 WHERE id=?",
            (now_str(), subgroup_id),
        )


# -------------------- дисциплины --------------------
class DiscRepo(BaseRepo):
    TABLE = "dct_disc"

    @classmethod
    def create(cls, discName, stageYear=1, note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, discName, stageYear, note) "
            "VALUES (?, 0, ?, ?, ?)",
            (now_str(), discName, stageYear, note),
        )

    @classmethod
    def update(cls, id_, discName, stageYear=1, note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, discName=?, "
            "stageYear=?, note=? WHERE id=?",
            (now_str(), discName, stageYear, note, id_),
        )


# -------------------- работы --------------------
class WorkRepo(BaseRepo):
    TABLE = "dct_work"

    @classmethod
    def by_disc(cls, disc_id):
        return fetch(
            "SELECT * FROM dct_work "
            "WHERE disc_id=? AND deleted=0 ORDER BY id",
            (disc_id,),
        )

    @classmethod
    def create(cls, disc_id, workName, workDescription="", note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, disc_id, "
            "workName, workDescription, note) VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), disc_id, workName, workDescription, note),
        )

    @classmethod
    def update(cls, id_, disc_id, workName, workDescription="", note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, disc_id=?, workName=?, "
            "workDescription=?, note=? WHERE id=?",
            (now_str(), disc_id, workName, workDescription, note, id_),
        )


# -------------------- студенты --------------------
class StudentRepo(BaseRepo):
    TABLE = "dct_student"

    @classmethod
    def all_full(cls) -> list:
        return fetch(
            """
            SELECT s.*, gl.groupName, gl.startYear,
                   g.subgroupNumber, g.id AS subgroup_id
            FROM dct_student s
            JOIN dct_group g      ON g.id  = s.group_id
            JOIN dct_groupList gl ON gl.id = g.group_id
            WHERE s.deleted = 0 AND g.deleted = 0 AND gl.deleted = 0
            ORDER BY s.family, s.name
            """
        )

    @classmethod
    def by_subgroup(cls, subgroup_id):
        return fetch(
            "SELECT * FROM dct_student "
            "WHERE group_id=? AND deleted=0 ORDER BY family, name",
            (subgroup_id,),
        )

    @classmethod
    def create(cls, family, name, group_id, sename="", budgetForm=1,
               vkLink="", gitLink="", note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, family, name, "
            "sename, group_id, budgetForm, vkLink, gitLink, note) "
            "VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now_str(), family, name, sename, group_id,
             int(budgetForm), vkLink, gitLink, note),
        )

    @classmethod
    def update(cls, id_, family, name, group_id, sename="", budgetForm=1,
               vkLink="", gitLink="", note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, family=?, name=?, "
            "sename=?, group_id=?, budgetForm=?, vkLink=?, gitLink=?, "
            "note=? WHERE id=?",
            (now_str(), family, name, sename, group_id,
             int(budgetForm), vkLink, gitLink, note, id_),
        )


# -------------------- успеваемость --------------------
BASE_RECORDS_QUERY = """
SELECT e.id                     AS id,
       e.grad                   AS grad,
       e.dateGrad               AS date_grad,
       e.note                   AS note,
       s.id                     AS student_id,
       s.family || ' ' || s.name
           || COALESCE(' ' || s.sename, '')  AS student_fio,
       g.id                     AS group_id,
       g.subgroupNumber         AS subgroup_num,
       gl.id                    AS group_list_id,
       gl.groupName             AS group_name,
       gl.startYear             AS start_year,
       d.id                     AS disc_id,
       d.discName               AS disc_name,
       w.id                     AS work_id,
       w.workName               AS work_name
FROM educationProcces e
JOIN dct_student s   ON s.id  = e.student_id
JOIN dct_group g     ON g.id  = s.group_id
JOIN dct_groupList gl ON gl.id = g.group_id
JOIN dct_work w      ON w.id  = e.work_id
JOIN dct_disc d      ON d.id  = w.disc_id
WHERE e.deleted = 0 AND s.deleted = 0 AND g.deleted = 0
  AND gl.deleted = 0 AND w.deleted = 0 AND d.deleted = 0
"""


class EduRepo(BaseRepo):
    TABLE = "educationProcces"

    @classmethod
    def all_joined(cls) -> list:
        return fetch(BASE_RECORDS_QUERY + " ORDER BY e.dateGrad DESC, e.id DESC")

    @classmethod
    def find(cls, student_id, work_id):
        return fetch_one(
            f"SELECT * FROM {cls.TABLE} "
            "WHERE student_id=? AND work_id=? AND deleted=0",
            (student_id, work_id),
        )

    @classmethod
    def create(cls, student_id, work_id, grad=None, dateGrad=None, note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} (update_date, deleted, student_id, "
            "work_id, grad, dateGrad, note) VALUES (?, 0, ?, ?, ?, ?, ?)",
            (now_str(), student_id, work_id, grad, dateGrad, note),
        )

    @classmethod
    def update(cls, id_, student_id, work_id, grad=None,
               dateGrad=None, note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, student_id=?, "
            "work_id=?, grad=?, dateGrad=?, note=? WHERE id=?",
            (now_str(), student_id, work_id, grad, dateGrad, note, id_),
        )