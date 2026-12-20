"""Отчёты: ведомость и сводка. SQL вынесен в ReportRepo."""
import tkinter as tk
from tkinter import ttk, messagebox

from repos import (
    DiscRepo, GroupListRepo, ReportRepo, avg_numeric,
)
from constants import (
    GRADE_TO_LABEL, GRADE_TYPE_PASSFAIL,
)


class GroupReportWindow(tk.Toplevel):
    """Ведомость по группе: матрица студенты × работы."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Ведомость по группе")
        self.geometry("1200x700")
        self._groups = []
        self._discs = []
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
        disc_id = discipline["id"] if discipline else None

        # Один запрос на все данные (п. 1.3 — без N+1)
        students = ReportRepo.group_students(group["id"])
        works = ReportRepo.works_for_disc(disc_id)
        marks = ReportRepo.marks_for_group(group["id"], disc_id)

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
            fio = s["fio"]
            values = [fio]
            # Собираем все оценки по студенту (только числовые для среднего)
            numeric_grades = []
            for w in works:
                g = marks.get((s["id"], w["id"]))
                if g is None:
                    values.append("—")
                else:
                    values.append(GRADE_TO_LABEL.get(g, ""))
                    if g in (2, 3, 4, 5):
                        numeric_grades.append(g)
            avg = avg_numeric(numeric_grades)
            values.append(f"{avg:.2f}" if avg is not None else "—")
            tree.insert("", tk.END, values=values)

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)


class SummaryReportWindow(tk.Toplevel):
    """Сводный отчёт: средние баллы / зачёты по дисциплине для группы."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Сводный отчёт успеваемости группы")
        self.geometry("1200x700")
        self._discs = []
        self._groups = []
        self._build()
        self._load_options()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Дисциплина:").pack(side=tk.LEFT)
        self.disc_cb = ttk.Combobox(top, state="readonly", width=30)
        self.disc_cb.pack(side=tk.LEFT, padx=5)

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

        # Один запрос на все оценки (без N+1) — ReportRepo
        students, by_student, total = ReportRepo.group_summary(
            group["id"], discipline["id"])

        if total == 0:
            messagebox.showinfo("Информация",
                                 "По дисциплине ещё нет работ")
            return

        for w in self.table_frame.winfo_children():
            w.destroy()

        is_passfail = discipline.get("gradeType") == GRADE_TYPE_PASSFAIL
        avg_col_title = ("Зачёт" if is_passfail else "Средний балл")

        cols = ("fio", "group", "avg", "cnt")
        tree = ttk.Treeview(self.table_frame, columns=cols,
                             show="headings")
        tree.heading("fio", text="Студент")
        tree.heading("group", text="Группа")
        tree.heading("avg", text=avg_col_title)
        tree.heading("cnt", text="Сдано работ")
        tree.column("fio", width=300)
        tree.column("group", width=180, anchor="center")
        tree.column("avg", width=150, anchor="center")
        tree.column("cnt", width=150, anchor="center")

        for s in students:
            grades = by_student.get(s["id"], [])
            if is_passfail:
                passed = sum(1 for g in grades if g == 1)
                avg_str = f"{passed}/{len(grades)}" if grades else "—"
            else:
                avg = avg_numeric(grades)
                avg_str = f"{avg:.2f}" if avg is not None else "—"
            tree.insert("", tk.END, values=(
                s["fio"],
                group["groupName"],
                avg_str,
                f"{len(grades)}/{total}",
            ))

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)