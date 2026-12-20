"""Отчёты."""
import tkinter as tk
from tkinter import ttk, messagebox

from database import fetch, fetch_one
from repos import DiscRepo, GroupRepo, StudentRepo, GRADE_TO_LABEL


class GroupReportWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Ведомость по группе")
        self.geometry("1100x650")
        self._build()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Дисциплина:").pack(side=tk.LEFT)
        self.disc_var = tk.StringVar()
        self.disc_cb = ttk.Combobox(top, textvariable=self.disc_var,
                                     state="readonly", width=35)
        self.disc_cb.pack(side=tk.LEFT, padx=5)

        ttk.Label(top, text="Группа:").pack(side=tk.LEFT, padx=(20, 0))
        self.group_var = tk.StringVar()
        self.group_cb = ttk.Combobox(top, textvariable=self.group_var,
                                      state="readonly", width=25)
        self.group_cb.pack(side=tk.LEFT, padx=5)

        ttk.Button(top, text="Сформировать",
                   command=self._build_report).pack(side=tk.LEFT, padx=10)

        self.table_frame = ttk.Frame(self, padding=10)
        self.table_frame.pack(fill=tk.BOTH, expand=True)
        self._load_options()

    def _load_options(self):
        self.discs = DiscRepo.all(order_by="discName")
        self.disc_cb["values"] = [d["discName"] for d in self.discs]
        self.groups = GroupRepo.all_full()
        self.group_cb["values"] = [
            f"{g['groupName']} / {g['subgroupNumber']}"
            if g["subgroupNumber"] else g["groupName"]
            for g in self.groups
        ]

    def _build_report(self):
        di, gi = self.disc_cb.current(), self.group_cb.current()
        if di < 0 or gi < 0:
            messagebox.showwarning("Внимание", "Выберите дисциплину и группу")
            return
        disc, group = self.discs[di], self.groups[gi]
        works = fetch(
            "SELECT * FROM dct_work WHERE disc_id=? AND deleted=0 ORDER BY id",
            (disc["id"],))
        students = StudentRepo.by_subgroup(group["id"])

        for w in self.table_frame.winfo_children():
            w.destroy()

        cols = ["fio"] + [f"w{i}" for i in range(len(works))] + ["avg"]
        tree = ttk.Treeview(self.table_frame, columns=cols, show="headings")
        tree.heading("fio", text="ФИО")
        tree.column("fio", width=260)
        for i, w in enumerate(works):
            tree.heading(f"w{i}", text=w["workName"])
            tree.column(f"w{i}", width=110, anchor="center")
        tree.heading("avg", text="Средний балл")
        tree.column("avg", width=120, anchor="center")

        for s in students:
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            values = [fio]
            grades = []
            for w in works:
                row = fetch_one(
                    "SELECT grad FROM educationProcces "
                    "WHERE student_id=? AND work_id=? AND deleted=0",
                    (s["id"], w["id"]))
                if row and row["grad"] is not None:
                    values.append(GRADE_TO_LABEL.get(row["grad"], ""))
                    grades.append(row["grad"])
                else:
                    values.append("—")
            values.append(f"{sum(grades)/len(grades):.2f}" if grades else "—")
            tree.insert("", tk.END, values=values)

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)


class SummaryReportWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Сводный отчёт успеваемости курса")
        self.geometry("1000x650")
        self._build()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        ttk.Label(top, text="Дисциплина:").pack(side=tk.LEFT)
        self.disc_var = tk.StringVar()
        self.disc_cb = ttk.Combobox(top, textvariable=self.disc_var,
                                     state="readonly", width=40)
        self.disc_cb.pack(side=tk.LEFT, padx=5)
        ttk.Button(top, text="Сформировать",
                   command=self._build_report).pack(side=tk.LEFT, padx=10)
        self.table_frame = ttk.Frame(self, padding=10)
        self.table_frame.pack(fill=tk.BOTH, expand=True)
        self.discs = DiscRepo.all(order_by="discName")
        self.disc_cb["values"] = [d["discName"] for d in self.discs]

    def _build_report(self):
        di = self.disc_cb.current()
        if di < 0:
            messagebox.showwarning("Внимание", "Выберите дисциплину")
            return
        disc = self.discs[di]
        works = fetch(
            "SELECT * FROM dct_work WHERE disc_id=? AND deleted=0 ORDER BY id",
            (disc["id"],))
        if not works:
            messagebox.showinfo("Информация",
                                 "По дисциплине ещё нет работ")
            return

        work_ids = tuple(w["id"] for w in works)
        ph = ",".join("?" for _ in work_ids)
        rows = fetch(
            f"""
            SELECT s.id,
                   s.family || ' ' || s.name
                       || COALESCE(' ' || s.sename, '') AS fio,
                   gl.groupName,
                   COALESCE(dg.subgroupNumber, 0) AS subgroupNumber,
                   ROUND(AVG(e.grad), 2) AS avg_grade,
                   COUNT(e.grad)         AS cnt
            FROM dct_student s
            JOIN dct_groupList gl ON gl.id = s.group_id
            LEFT JOIN dct_group dg ON dg.id = s.subgroup_id
                 AND dg.deleted=0
            LEFT JOIN educationProcces e
                   ON e.student_id = s.id
                  AND e.deleted = 0
                  AND e.work_id IN ({ph})
            WHERE s.deleted = 0 AND gl.deleted = 0
            GROUP BY s.id
            ORDER BY avg_grade DESC, s.family
            """,
            work_ids,
        )

        for w in self.table_frame.winfo_children():
            w.destroy()

        cols = ("fio", "group", "avg", "cnt")
        tree = ttk.Treeview(self.table_frame, columns=cols, show="headings")
        tree.heading("fio", text="Студент")
        tree.heading("group", text="Группа")
        tree.heading("avg", text="Средний балл")
        tree.heading("cnt", text="Сдано работ")
        tree.column("fio", width=300)
        tree.column("group", width=150, anchor="center")
        tree.column("avg", width=150, anchor="center")
        tree.column("cnt", width=150, anchor="center")

        total = len(works)
        for r in rows:
            g_lbl = (f"{r['groupName']}/{r['subgroupNumber']}"
                     if r["subgroupNumber"] else r["groupName"])
            tree.insert("", tk.END, values=(
                r["fio"], g_lbl,
                r["avg_grade"] if r["avg_grade"] is not None else "—",
                f"{r['cnt']}/{total}",
            ))

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)