"""Отчёты."""
import tkinter as tk
from tkinter import ttk, messagebox

from database import fetch, fetch_one
from repos import (
    DiscRepo, GroupListRepo, StudentRepo, WorkRepo, GRADE_TO_LABEL,
)


class GroupReportWindow(tk.Toplevel):
    """Ведомость по группе.

    Фильтры:
      • Год поступления  (обязателен)
      • Группа           (обязателен, без подгрупп)
      • Дисциплина       (опционально; «…» = все дисциплины)
    """

    def __init__(self, master):
        super().__init__(master)
        self.title("Ведомость по группе")
        self.geometry("1200x700")
        self._build()
        self._load_options()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Год поступления:").pack(side=tk.LEFT)
        self.year_cb = ttk.Combobox(top, state="readonly", width=10)
        self.year_cb.pack(side=tk.LEFT, padx=5)
        self.year_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._on_year())

        ttk.Label(top, text="Группа:").pack(side=tk.LEFT, padx=(15, 0))
        self.group_cb = ttk.Combobox(top, state="readonly", width=22)
        self.group_cb.pack(side=tk.LEFT, padx=5)

        ttk.Label(top, text="Дисциплина:").pack(side=tk.LEFT,
                                                   padx=(15, 0))
        self.disc_cb = ttk.Combobox(top, state="readonly", width=30)
        self.disc_cb.pack(side=tk.LEFT, padx=5)

        ttk.Button(top, text="Сформировать",
                   command=self._build_report).pack(side=tk.LEFT,
                                                       padx=10)

        self.table_frame = ttk.Frame(self, padding=10)
        self.table_frame.pack(fill=tk.BOTH, expand=True)

    def _load_options(self):
        self._all_groups = GroupListRepo.all(order_by="groupName")
        years = sorted({g["startYear"] for g in self._all_groups},
                       reverse=True)
        self.year_cb["values"] = [str(y) for y in years]
        if years:
            self.year_cb.current(0)
        self._on_year()

        self._discs = DiscRepo.all(order_by="discName")
        self.disc_cb["values"] = ["…"] + [d["discName"]
                                            for d in self._discs]
        self.disc_cb.current(0)

    def _on_year(self):
        v = self.year_cb.get()
        try:
            year = int(v) if v else None
        except ValueError:
            year = None
        groups = self._all_groups
        if year is not None:
            groups = [g for g in groups if g["startYear"] == year]
        self._groups = groups
        self.group_cb["values"] = [g["groupName"] for g in groups]
        if groups:
            self.group_cb.current(0)
        else:
            self.group_cb.set("")

    def _build_report(self):
        gi = self.group_cb.current()
        if gi < 0:
            messagebox.showwarning("Внимание", "Выберите группу")
            return
        group = self._groups[gi]

        di = self.disc_cb.current()
        discipline = self._discs[di - 1] if di > 0 else None

        # Студенты группы (без подгрупп)
        students = fetch(
            "SELECT * FROM dct_student WHERE group_id=? AND deleted=0 "
            "ORDER BY family, name", (group["id"],))

        # Работы
        if discipline:
            works = fetch(
                "SELECT * FROM dct_work WHERE disc_id=? AND deleted=0 "
                "ORDER BY id", (discipline["id"],))
        else:
            works = fetch(
                "SELECT * FROM dct_work WHERE deleted=0 "
                "ORDER BY disc_id, id")

        for w in self.table_frame.winfo_children():
            w.destroy()

        cols = ["fio"] + [f"w{i}" for i in range(len(works))] + ["avg"]
        tree = ttk.Treeview(self.table_frame, columns=cols,
                             show="headings")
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
            values.append(
                f"{sum(grades) / len(grades):.2f}" if grades else "—")
            tree.insert("", tk.END, values=values)

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)


class SummaryReportWindow(tk.Toplevel):
    """Сводный отчёт успеваемости группы.

    Фильтры (все обязательны):
      • Дисциплина
      • Год поступления
      • Группа (без подгрупп)
    """

    def __init__(self, master):
        super().__init__(master)
        self.title("Сводный отчёт успеваемости группы")
        self.geometry("1200x700")
        self._build()
        self._load_options()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Дисциплина:").pack(side=tk.LEFT)
        self.disc_cb = ttk.Combobox(top, state="readonly", width=30)
        self.disc_cb.pack(side=tk.LEFT, padx=5)
        self.disc_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._on_disc())

        ttk.Label(top, text="Год поступления:").pack(
            side=tk.LEFT, padx=(15, 0))
        self.year_cb = ttk.Combobox(top, state="readonly", width=10)
        self.year_cb.pack(side=tk.LEFT, padx=5)
        self.year_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._on_year())

        ttk.Label(top, text="Группа:").pack(side=tk.LEFT,
                                              padx=(15, 0))
        self.group_cb = ttk.Combobox(top, state="readonly", width=22)
        self.group_cb.pack(side=tk.LEFT, padx=5)

        ttk.Button(top, text="Сформировать",
                   command=self._build_report).pack(side=tk.LEFT,
                                                       padx=10)

        self.table_frame = ttk.Frame(self, padding=10)
        self.table_frame.pack(fill=tk.BOTH, expand=True)

    def _load_options(self):
        self._discs = DiscRepo.all(order_by="discName")
        self.disc_cb["values"] = [d["discName"] for d in self._discs]
        self.disc_cb.set("")

        self._all_groups = GroupListRepo.all(order_by="groupName")
        years = sorted({g["startYear"] for g in self._all_groups},
                       reverse=True)
        self.year_cb["values"] = [str(y) for y in years]
        self.year_cb.set("")

        self._groups = []
        self.group_cb["values"] = []
        self.group_cb.set("")

    def _on_disc(self):
        # Дисциплина не влияет на список лет/групп — просто игнорируем
        pass

    def _on_year(self):
        v = self.year_cb.get()
        try:
            year = int(v) if v else None
        except ValueError:
            year = None
        if year is None:
            self._groups = []
            self.group_cb["values"] = []
            self.group_cb.set("")
            return
        groups = [g for g in self._all_groups
                  if g["startYear"] == year]
        self._groups = groups
        self.group_cb["values"] = [g["groupName"] for g in groups]
        if groups:
            self.group_cb.current(0)
        else:
            self.group_cb.set("")

    def _build_report(self):
        di = self.disc_cb.current()
        yi = self.year_cb.current()
        gi = self.group_cb.current()
        if di < 0 or yi < 0 or gi < 0:
            messagebox.showwarning(
                "Внимание",
                "Выберите дисциплину, год поступления и группу")
            return
        discipline = self._discs[di]
        group = self._groups[gi]

        works = fetch(
            "SELECT * FROM dct_work WHERE disc_id=? AND deleted=0 "
            "ORDER BY id", (discipline["id"],))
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
                   ROUND(AVG(e.grad), 2) AS avg_grade,
                   COUNT(e.grad) AS cnt
            FROM dct_student s
            LEFT JOIN educationProcces e
                   ON e.student_id = s.id
                  AND e.deleted = 0
                  AND e.work_id IN ({ph})
            WHERE s.group_id = ? AND s.deleted = 0
            GROUP BY s.id
            ORDER BY avg_grade DESC, s.family
            """,
            work_ids + (group["id"],))

        for w in self.table_frame.winfo_children():
            w.destroy()

        cols = ("fio", "group", "avg", "cnt")
        tree = ttk.Treeview(self.table_frame, columns=cols,
                             show="headings")
        tree.heading("fio", text="Студент")
        tree.heading("group", text="Группа")
        tree.heading("avg", text="Средний балл")
        tree.heading("cnt", text="Сдано работ")
        tree.column("fio", width=300)
        tree.column("group", width=180, anchor="center")
        tree.column("avg", width=150, anchor="center")
        tree.column("cnt", width=150, anchor="center")

        total = len(works)
        for r in rows:
            tree.insert("", tk.END, values=(
                r["fio"],
                group["groupName"],
                r["avg_grade"] if r["avg_grade"] is not None else "—",
                f"{r['cnt']}/{total}",
            ))

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)