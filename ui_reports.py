"""Отчёты."""
import tkinter as tk
from tkinter import ttk, messagebox

from repos import (
    DiscRepo, GroupListRepo, ReportRepo, effective_grade,
)


def _make_sortable(tree, cols, sort_state):
    """Привязывает сортировку по клику на заголовок."""
    def sort_by(col, reverse):
        items = [(tree.set(k, col), k) for k in tree.get_children("")]

        def _key(t):
            v = t[0]
            if v in ("—", ""):
                return (1, 0.0, "")
            try:
                return (0, float(v), "")
            except ValueError:
                return (0, 0.0, v.lower())

        items.sort(key=_key, reverse=reverse)
        for i, (_, k) in enumerate(items):
            tree.move(k, "", i)
        sort_state["col"] = col
        sort_state["reverse"] = reverse
        tree.heading(col, command=lambda: sort_by(col, not reverse))

    for c in cols:
        tree.heading(c, command=lambda col=c: sort_by(col, False))


class GroupReportWindow(tk.Toplevel):
    """Ведомость по группе.

    Фильтры:
      • Год поступления (обязателен)
      • Группа          (обязателен)
      • Дисциплина      (опционально, "…" = все доступные)
    Дисциплины фильтруются по выбранной группе: показываются только те,
    по которым есть сдачи у студентов группы.
    """

    def __init__(self, master):
        super().__init__(master)
        self.title("Ведомость по группе")
        self.geometry("1300x720")
        self._sort = {"col": None, "reverse": False}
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
        self.group_cb.bind("<<ComboboxSelected>>",
                            lambda e: self._on_group())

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
            self._on_group()
        else:
            self.group_cb.set("")
            self._discs = []
            self.disc_cb["values"] = ["…"]
            self.disc_cb.current(0)

    def _on_group(self):
        gi = self.group_cb.current()
        if gi < 0:
            self._discs = []
            self.disc_cb["values"] = ["…"]
            self.disc_cb.current(0)
            return
        group = self._groups[gi]
        self._discs = ReportRepo.disciplines_for_group(group["id"])
        self.disc_cb["values"] = ["…"] + [d["discName"]
                                            for d in self._discs]
        self.disc_cb.current(0)

    def _build_report(self):
        gi = self.group_cb.current()
        if gi < 0:
            messagebox.showwarning("Внимание", "Выберите группу")
            return
        group = self._groups[gi]

        di = self.disc_cb.current()
        if di > 0:
            discipline = self._discs[di - 1]
            disc_ids = [discipline["id"]]
        else:
            discipline = None
            disc_ids = [d["id"] for d in self._discs]

        students = ReportRepo.group_students(group["id"])
        works = ReportRepo.works_for_discs(disc_ids)
        marks = ReportRepo.marks_for_group(group["id"], disc_ids)

        for w in self.table_frame.winfo_children():
            w.destroy()

        if not works:
            ttk.Label(self.table_frame,
                       text="У группы нет сданных работ",
                       font=("TkDefaultFont", 11)).pack(pady=40)
            return

        cols = (["fio"]
                + [f"w{i}" for i in range(len(works))]
                + ["avg", "result", "ach"])
        tree = ttk.Treeview(self.table_frame, columns=cols,
                             show="headings")
        tree.heading("fio", text="ФИО")
        tree.column("fio", width=240)
        for i, w in enumerate(works):
            tree.heading(f"w{i}", text=w["workName"])
            tree.column(f"w{i}", width=90, anchor="center")
        tree.heading("avg", text="Средний балл")
        tree.column("avg", width=110, anchor="center")
        tree.heading("result", text="Результат курса")
        tree.column("result", width=130, anchor="center")
        tree.heading("ach", text="Достижений")
        tree.column("ach", width=100, anchor="center")

        for s in students:
            values = [s["fio"]]
            raw_grades = []
            eff_grades = []
            ach_count = 0
            for w in works:
                m = marks.get((s["id"], w["id"]))
                if m and m[0] is not None:
                    grad, has_ach = m
                    eff = effective_grade(grad, has_ach)
                    values.append(str(eff))
                    raw_grades.append(grad)
                    eff_grades.append(eff)
                    if has_ach:
                        ach_count += 1
                else:
                    values.append("—")

            avg_raw = (sum(raw_grades) / len(raw_grades)
                        if raw_grades else None)
            avg_eff = (sum(eff_grades) / len(eff_grades)
                        if eff_grades else None)
            values.append(f"{avg_raw:.2f}" if avg_raw is not None
                           else "—")
            values.append(f"{avg_eff:.2f}" if avg_eff is not None
                           else "—")
            values.append(str(ach_count))
            tree.insert("", tk.END, values=values)

        _make_sortable(tree, cols, self._sort)

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)


class StreamReportWindow(tk.Toplevel):
    """Ведомость по потоку (год + форма)."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Ведомость по потоку")
        self.geometry("1300x720")
        self._sort = {"col": None, "reverse": False}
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
                           lambda e: self._on_filter_change())

        ttk.Label(top, text="Форма:").pack(side=tk.LEFT, padx=(15, 0))
        self.full_cb = ttk.Combobox(top, state="readonly", width=10,
                                     values=["Очно", "Заочно"])
        self.full_cb.current(0)
        self.full_cb.pack(side=tk.LEFT, padx=5)
        self.full_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._on_filter_change())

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
        years = sorted({gl["startYear"]
                        for gl in GroupListRepo.all()}, reverse=True)
        self.year_cb["values"] = [str(y) for y in years]
        if years:
            self.year_cb.current(0)
        self._on_filter_change()

    def _on_filter_change(self):
        yi = self.year_cb.current()
        if yi < 0:
            return
        year = int(self.year_cb.get())
        is_full = 1 if self.full_cb.get() == "Очно" else 0
        self._discs = ReportRepo.disciplines_for_stream(year, is_full)
        self.disc_cb["values"] = ["…"] + [d["discName"]
                                            for d in self._discs]
        self.disc_cb.current(0)

    def _build_report(self):
        yi = self.year_cb.current()
        if yi < 0:
            messagebox.showwarning(
                "Внимание", "Выберите год поступления")
            return
        year = int(self.year_cb.get())
        is_full = 1 if self.full_cb.get() == "Очно" else 0

        di = self.disc_cb.current()
        if di > 0:
            disc_ids = [self._discs[di - 1]["id"]]
        else:
            disc_ids = [d["id"] for d in self._discs]

        students = ReportRepo.stream_students(year, is_full)
        works = ReportRepo.works_for_discs(disc_ids)
        marks = ReportRepo.marks_for_stream(year, is_full, disc_ids)

        for w in self.table_frame.winfo_children():
            w.destroy()

        if not works:
            ttk.Label(self.table_frame,
                       text="У потока нет сданных работ",
                       font=("TkDefaultFont", 11)).pack(pady=40)
            return

        cols = (["fio", "group"]
                + [f"w{i}" for i in range(len(works))]
                + ["avg", "result", "ach"])
        tree = ttk.Treeview(self.table_frame, columns=cols,
                             show="headings")
        tree.heading("fio", text="ФИО")
        tree.column("fio", width=220)
        tree.heading("group", text="Группа")
        tree.column("group", width=110, anchor="center")
        for i, w in enumerate(works):
            tree.heading(f"w{i}", text=w["workName"])
            tree.column(f"w{i}", width=85, anchor="center")
        tree.heading("avg", text="Средний балл")
        tree.column("avg", width=110, anchor="center")
        tree.heading("result", text="Результат курса")
        tree.column("result", width=130, anchor="center")
        tree.heading("ach", text="Достижений")
        tree.column("ach", width=100, anchor="center")

        for s in students:
            values = [s["fio"], s["groupName"]]
            raw_grades = []
            eff_grades = []
            ach_count = 0
            for w in works:
                m = marks.get((s["id"], w["id"]))
                if m and m[0] is not None:
                    grad, has_ach = m
                    eff = effective_grade(grad, has_ach)
                    values.append(str(eff))
                    raw_grades.append(grad)
                    eff_grades.append(eff)
                    if has_ach:
                        ach_count += 1
                else:
                    values.append("—")

            avg_raw = (sum(raw_grades) / len(raw_grades)
                        if raw_grades else None)
            avg_eff = (sum(eff_grades) / len(eff_grades)
                        if eff_grades else None)
            values.append(f"{avg_raw:.2f}" if avg_raw is not None
                           else "—")
            values.append(f"{avg_eff:.2f}" if avg_eff is not None
                           else "—")
            values.append(str(ach_count))
            tree.insert("", tk.END, values=values)

        _make_sortable(tree, cols, self._sort)

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)


class SummaryReportWindow(tk.Toplevel):
    """Сводный отчёт успеваемости группы."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Сводный отчёт успеваемости группы")
        self.geometry("1200x700")
        self._sort = {"col": None, "reverse": False}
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
        self.group_cb.bind("<<ComboboxSelected>>",
                            lambda e: self._on_group())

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
            self._on_group()
        else:
            self.group_cb.set("")
            self._discs = []
            self.disc_cb["values"] = []
            self.disc_cb.set("")

    def _on_group(self):
        gi = self.group_cb.current()
        if gi < 0:
            self._discs = []
            self.disc_cb["values"] = []
            self.disc_cb.set("")
            return
        group = self._groups[gi]
        self._discs = ReportRepo.disciplines_for_group(group["id"])
        self.disc_cb["values"] = [d["discName"] for d in self._discs]
        if self._discs:
            self.disc_cb.current(0)
        else:
            self.disc_cb.set("")

    def _build_report(self):
        gi = self.group_cb.current()
        di = self.disc_cb.current()
        if gi < 0:
            messagebox.showwarning("Внимание", "Выберите группу")
            return
        if di < 0:
            messagebox.showwarning(
                "Внимание",
                "У группы нет дисциплин с оценками "
                "или дисциплина не выбрана")
            return
        group = self._groups[gi]
        discipline = self._discs[di]

        works = ReportRepo.works_for_discs([discipline["id"]])
        if not works:
            messagebox.showinfo("Информация",
                                 "По дисциплине ещё нет работ")
            return

        students = ReportRepo.group_students(group["id"])
        marks = ReportRepo.marks_for_group(group["id"],
                                             [discipline["id"]])

        for w in self.table_frame.winfo_children():
            w.destroy()

        cols = ("fio", "group", "avg", "result", "ach")
        tree = ttk.Treeview(self.table_frame, columns=cols,
                             show="headings")
        tree.heading("fio", text="Студент")
        tree.heading("group", text="Группа")
        tree.heading("avg", text="Средний балл")
        tree.heading("result", text="Результат курса")
        tree.heading("ach", text="Достижений")
        tree.column("fio", width=300)
        tree.column("group", width=180, anchor="center")
        tree.column("avg", width=130, anchor="center")
        tree.column("result", width=140, anchor="center")
        tree.column("ach", width=110, anchor="center")

        for s in students:
            raw_grades = []
            eff_grades = []
            ach_count = 0
            for w in works:
                m = marks.get((s["id"], w["id"]))
                if m and m[0] is not None:
                    grad, has_ach = m
                    raw_grades.append(grad)
                    eff_grades.append(effective_grade(grad, has_ach))
                    if has_ach:
                        ach_count += 1

            avg_raw = (sum(raw_grades) / len(raw_grades)
                        if raw_grades else None)
            avg_eff = (sum(eff_grades) / len(eff_grades)
                        if eff_grades else None)
            tree.insert("", tk.END, values=(
                s["fio"],
                group["groupName"],
                f"{avg_raw:.2f}" if avg_raw is not None else "—",
                f"{avg_eff:.2f}" if avg_eff is not None else "—",
                str(ach_count),
            ))

        _make_sortable(tree, cols, self._sort)

        sb = ttk.Scrollbar(self.table_frame, orient=tk.VERTICAL,
                           command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)