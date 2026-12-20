
"""Репозитории — CRUD-операции над сущностями БД."""
from database import execute, fetch, fetch_one, now_str


class BaseRepo:
    TABLE = ""

    @classmethod
    def all(cls, include_deleted: bool = False, order_by: str = "id") -> list:
        where = "" if include_deleted else " WHERE deleted = 0"
        return fetch(f"SELECT * FROM {cls.TABLE}{where} ORDER BY {order_by}")

    @classmethod
    def get(cls, id_):
        return fetch_one(f"SELECT * FROM {cls.TABLE} WHERE id = ?", (id_,))

    @classmethod
    def soft_delete(cls, id_) -> None:
        execute(
            f"UPDATE {cls.TABLE} SET deleted = 1, update_date = ? WHERE id = ?",
            (now_str(), id_),
        )


class GroupListRepo(BaseRepo):
    TABLE = "dct_groupList"

    @classmethod
    def create(cls, groupName, startYear, isFull=1, note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, groupName, startYear, isFull, note) "
            "VALUES (?, 0, ?, ?, ?, ?)",
            (now_str(), groupName, startYear, int(isFull), note),
        )

    @classmethod
    def update(cls, id_, groupName, startYear, isFull=1, note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, groupName=?, "
            "startYear=?, isFull=?, note=? WHERE id=?",
            (now_str(), groupName, startYear, int(isFull), note, id_),
        )


class GroupRepo(BaseRepo):
    TABLE = "dct_group"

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

    @classmethod
    def update(cls, id_, group_id, subgroupNumber):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, group_id=?, "
            "subgroupNumber=? WHERE id=?",
            (now_str(), group_id, subgroupNumber, id_),
        )


class DiscRepo(BaseRepo):
    TABLE = "dct_disc"

    @classmethod
    def create(cls, discName, stageYear, note=""):
        return execute(
            f"INSERT INTO {cls.TABLE} "
            "(update_date, deleted, discName, stageYear, note) "
            "VALUES (?, 0, ?, ?, ?)",
            (now_str(), discName, stageYear, note),
        )

    @classmethod
    def update(cls, id_, discName, stageYear, note=""):
        execute(
            f"UPDATE {cls.TABLE} SET update_date=?, discName=?, "
            "stageYear=?, note=? WHERE id=?",
            (now_str(), discName, stageYear, note, id_),
        )


class WorkRepo(BaseRepo):
    TABLE = "dct_work"

    @classmethod
    def all_full(cls) -> list:
        return fetch(
            """
            SELECT w.*, d.discName
            FROM dct_work w
            JOIN dct_disc d ON d.id = w.disc_id
            WHERE w.deleted = 0 AND d.deleted = 0
            ORDER BY d.discName, w.workName
            """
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


class StudentRepo(BaseRepo):
    TABLE = "dct_student"

    @classmethod
    def all_full(cls) -> list:
        return fetch(
            """
            SELECT s.*,
                   gl.groupName, g.subgroupNumber
            FROM dct_student s
            JOIN dct_group g        ON g.id  = s.group_id
            JOIN dct_groupList gl   ON gl.id = g.group_id
            WHERE s.deleted = 0 AND g.deleted = 0 AND gl.deleted = 0
            ORDER BY s.family, s.name
            """
        )

    @classmethod
    def by_group(cls, group_id):
        return fetch(
            """
            SELECT * FROM dct_student
            WHERE group_id = ? AND deleted = 0
            ORDER BY family, name
            """,
            (group_id,),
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


class EduRepo(BaseRepo):
    TABLE = "educationProcces"

    @classmethod
    def all_full(cls, limit: int = 200) -> list:
        return fetch(
            f"""
            SELECT e.*,
                   s.family || ' ' || s.name ||
                       COALESCE(' ' || s.sename, '') AS student_name,
                   w.workName AS work_name,
                   d.discName AS disc_name
            FROM educationProcces e
            JOIN dct_student s ON s.id = e.student_id
            JOIN dct_work    w ON w.id = e.work_id
            JOIN dct_disc    d ON d.id = w.disc_id
            WHERE e.deleted = 0
            ORDER BY e.dateGrad DESC, e.id DESC
            LIMIT {limit}
            """
        )

    @classmethod
    def find(cls, student_id, work_id):
        return fetch_one(
            f"SELECT * FROM {cls.TABLE} "
            "WHERE student_id = ? AND work_id = ? AND deleted = 0",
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