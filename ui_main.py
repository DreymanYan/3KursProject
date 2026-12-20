"""Главное окно — витрина управления учебным процессом."""
import tkinter as tk
from tkinter import ttk, messagebox

from database import init_db
from repos import (
    GroupListRepo, DiscRepo, StudentRepo, EduRepo, group_label,
)
from ui_utils import fmt_date_ui, open_modal
from ui_exam import ExamWindow
from ui_dicts import (
    GroupEditorWindow, DiscWorkEditorWindow, StudentEditorWindow,
)
from ui_reports import (
    GroupReportWindow, SummaryReportWindow, StreamReportWindow,
)

ALL = "…"


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Учёт успеваемости студентов")
        self.geometry("1300x780")
        init_db()

        self._filter_year = None
        self._filter_group = None
        self._filter_sub = None
        self._filter_disc = None
        self._filter_work = None
        self._selected_record_id = None

        self._build_menu()
        self._build_layout()
        self._refresh_all()

    def _build_menu(self):
        m = tk.Menu(self)
        fm = tk.Menu(m, tearoff=0)
        fm.add_command(label="Обновить", command=self._refresh_all)
        fm.add_separator()
        fm.add_command(label="Выход", command=self.destroy)
        m.add_cascade(label="Файл", menu=fm)
        self.config(menu=m)

    def _build_layout(self):
        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill=tk.X)

        ttk.Button(top, text="➕ Добавить сдачу экзамена",
                   command=self._open_add_exam).pack(side=tk.LEFT)
        ttk.Button(top, text="Обновить",
                   command=self._refresh_all).pack(side=tk.LEFT, padx=5)

        rf = ttk.LabelFrame(top, text="Отчёты", padding=5)
        rf.pack(side=tk.RIGHT)
        ttk.Button(rf, text="Ведомость по группе",
                   command=self._open_group_report).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(rf, text="Ведомость по потоку",
                   command=self._open_stream_report).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(rf, text="Сводный отчёт группы",
                   command=self._open_summary_report).pack(
            side=tk.LEFT, padx=2)

        self._build_filters()
        self._build_records()
        self._build_dictionaries_bar()

    def _build_dictionaries_bar(self):
        df = ttk.LabelFrame(self, text="Справочники", padding=8)
        df.pack(fill=tk.X, padx=10, pady=(0, 10))
        ttk.Button(df, text="Справочник групп",
                   command=self._open_group_editor).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(df, text="Справочник учебных работ",
                   command=self._open_discwork_editor).pack(
            side=tk.LEFT, padx=2)
        ttk.Button(df, text="Список студентов",
                   command=self._open_student_editor).pack(
            side=tk.LEFT, padx=2)

    def _build_filters(self):
        f = ttk.LabelFrame(self, text="Фильтры", padding=10)
        f.pack(fill=tk.X, padx=10, pady=(8, 0))

        def mk(row, col, label):
            ttk.Label(f, text=label).grid(row=row, column=col * 2,
                                            sticky="w", padx=(0, 4))
            cb = ttk.Combobox(f, state="readonly", width=18)
            cb.grid(row=row, column=col * 2 + 1, sticky="w",
                    padx=(0, 12), pady=2)
            return cb

        self.f_year = mk(0, 0, "Год поступления:")
        self.f_group = mk(0, 1, "Группа:")
        self.f_sub = mk(0, 2, "Подгруппа:")
        self.f_disc = mk(1, 0, "Дисциплина:")
        self.f_work = mk(1, 1, "Работа:")

        self.f_year.bind("<<ComboboxSelected>>",
                          lambda e: self._refresh_filters("year"))
        self.f_group.bind("<<ComboboxSelected>>",
                           lambda e: self._refresh_filters("group"))
        self.f_sub.bind("<<ComboboxSelected>>",
                         lambda e: self._refresh_filters("sub"))
        self.f_disc.bind("<<ComboboxSelected>>",
                          lambda e: self._refresh_filters("disc"))
        self.f_work.bind("<<ComboboxSelected>>",
                          lambda e: self._refresh_filters("work"))

    def _build_records(self):
        f = ttk.LabelFrame(self, text="Записи об успеваемости",
                            padding=10)
        f.pack(fill=tk.BOTH, expand=True, padx=10, pady=(8, 6))

        tools = ttk.Frame(f)
        tools.pack(fill=tk.X, pady=(0, 4))
        self.btn_edit = ttk.Button(
            tools, text="Редактировать", command=self._edit_selected,
            state="disabled")
        self.btn_edit.pack(side=tk.LEFT)
        self.btn_del = ttk.Button(
            tools, text="Удалить", command=self._delete_selected,
            state="disabled")
        self.btn_del.pack(side=tk.LEFT, padx=5)

        wrap = ttk.Frame(f)
        wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("id", "group", "student", "disc", "work",
                "grade", "ach", "date")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings",
                                  selectmode="browse")
        for c, t, w, a in [
            ("id", "ID", 50, "center"),
            ("group", "Группа", 110, "center"),
            ("student", "Студент", 240, "w"),
            ("disc", "Дисциплина", 180, "w"),
            ("work", "Работа", 180, "w"),
            ("grade", "Оценка", 80, "center"),
            ("ach", "Достиж.", 70, "center"),
            ("date", "Дата сдачи", 110, "center"),
        ]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=a)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(wrap, orient=tk.VERTICAL,
                            command=self.tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_row_select)

    def _refresh_all(self):
        self._refresh_filter_options(None)
        self._refresh_records()

    def _get_all_records(self):
        return EduRepo.all_joined()

    def _apply_filters(self, records, skip=None):
        if skip != "year" and self._filter_year is not None:
            records = [r for r in records
                       if r["start_year"] == self._filter_year]
        if skip != "group" and self._filter_group is not None:
            records = [r for r in records
                       if r["group_list_id"] == self._filter_group]
        if skip != "sub" and self._filter_sub is not None:
            records = [r for r in records
                       if r["subgroup_id"] == self._filter_sub]
        if skip != "disc" and self._filter_disc is not None:
            records = [r for r in records
                       if r["disc_id"] == self._filter_disc]
        if skip != "work" and self._filter_work is not None:
            records = [r for r in records
                       if r["work_id"] == self._filter_work]
        return records

    def _refresh_filter_options(self, changed):
        all_records = self._get_all_records()

        if changed != "year":
            base = self._apply_filters(all_records, skip="year")
            years = sorted({r["start_year"] for r in base},
                           reverse=True)
            self.f_year["values"] = [ALL] + [str(y) for y in years]
            if self._filter_year not in years:
                self._filter_year = None
            self.f_year.set(ALL if self._filter_year is None
                            else str(self._filter_year))

        if changed != "group":
            base = self._apply_filters(all_records, skip="group")
            groups = {}
            for r in base:
                groups[r["group_list_id"]] = r["group_name"]
            labels = [ALL] + [groups[g] for g in
                              sorted(groups, key=lambda x: groups[x])]
            self.f_group["values"] = labels
            if self._filter_group not in groups:
                self._filter_group = None
            self.f_group.set(ALL if self._filter_group is None
                             else groups[self._filter_group])

        if changed != "sub":
            base = self._apply_filters(all_records, skip="sub")
            subs = {}
            for r in base:
                if r["subgroup_id"] and r["subgroup_num"] > 0:
                    subs[r["subgroup_id"]] = group_label(
                        r["group_name"], r["subgroup_num"])
            labels = [ALL] + [subs[s] for s in
                              sorted(subs, key=lambda x: subs[x])]
            self.f_sub["values"] = labels
            if self._filter_sub not in subs:
                self._filter_sub = None
            self.f_sub.set(ALL if self._filter_sub is None
                           else subs[self._filter_sub])

        if changed != "disc":
            base = self._apply_filters(all_records, skip="disc")
            discs = {}
            for r in base:
                discs[r["disc_id"]] = r["disc_name"]
            labels = [ALL] + [discs[d] for d in
                              sorted(discs, key=lambda x: discs[x])]
            self.f_disc["values"] = labels
            if self._filter_disc not in discs:
                self._filter_disc = None
            self.f_disc.set(ALL if self._filter_disc is None
                            else discs[self._filter_disc])

        if changed != "work":
            base = self._apply_filters(all_records, skip="work")
            works = {}
            for r in base:
                works[r["work_id"]] = r["work_name"]
            labels = [ALL] + [works[w] for w in
                              sorted(works, key=lambda x: works[x])]
            self.f_work["values"] = labels
            if self._filter_work not in works:
                self._filter_work = None
            self.f_work.set(ALL if self._filter_work is None
                            else works[self._filter_work])

    def _refresh_filters(self, changed):
        all_records = self._get_all_records()

        if changed == "year":
            v = self.f_year.get()
            self._filter_year = None if v == ALL else int(v)
        elif changed == "group":
            v = self.f_group.get()
            self._filter_group = None
            if v != ALL:
                for r in self._apply_filters(all_records, skip="group"):
                    if r["group_name"] == v:
                        self._filter_group = r["group_list_id"]
                        break
        elif changed == "sub":
            v = self.f_sub.get()
            self._filter_sub = None
            if v != ALL:
                for r in self._apply_filters(all_records, skip="sub"):
                    if (r["subgroup_id"] and r["subgroup_num"] > 0
                            and group_label(r["group_name"],
                                             r["subgroup_num"]) == v):
                        self._filter_sub = r["subgroup_id"]
                        break
        elif changed == "disc":
            v = self.f_disc.get()
            self._filter_disc = None
            if v != ALL:
                for r in self._apply_filters(all_records, skip="disc"):
                    if r["disc_name"] == v:
                        self._filter_disc = r["disc_id"]
                        break
        elif changed == "work":
            v = self.f_work.get()
            self._filter_work = None
            if v != ALL:
                for r in self._apply_filters(all_records, skip="work"):
                    if r["work_name"] == v:
                        self._filter_work = r["work_id"]
                        break

        self._refresh_filter_options(changed)
        self._refresh_records()

    def _refresh_records(self):
        records = self._apply_filters(self._get_all_records())
        records.sort(key=lambda r: (r["date_grad"] or "", r["id"]),
                     reverse=True)
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for r in records:
            self.tree.insert(
                "", tk.END, iid=r["id"], values=(
                    r["id"],
                    group_label(r["group_name"], r["subgroup_num"]),
                    r["student_fio"],
                    r["disc_name"],
                    r["work_name"],
                    str(r["grad"]) if r["grad"] is not None else "—",
                    "+5" if r["has_achievement"] else "",
                    fmt_date_ui(r["date_grad"]),
                ))
        self._selected_record_id = None
        self.btn_edit.configure(state="disabled")
        self.btn_del.configure(state="disabled")

    def _on_row_select(self, _e=None):
        sel = self.tree.selection()
        self._selected_record_id = int(sel[0]) if sel else None
        state = "normal" if self._selected_record_id else "disabled"
        self.btn_edit.configure(state=state)
        self.btn_del.configure(state=state)

    def _open_add_exam(self):
        win = ExamWindow(self, on_saved=self._refresh_all)
        open_modal(self, win)

    def _edit_selected(self):
        if not self._selected_record_id:
            return
        win = ExamWindow(self, record_id=self._selected_record_id,
                          on_saved=self._refresh_all)
        open_modal(self, win)

    def _delete_selected(self):
        if not self._selected_record_id:
            return
        if not messagebox.askyesno("Подтверждение",
                                     "Удалить запись?"):
            return
        EduRepo.soft_delete(self._selected_record_id)
        self._refresh_all()

    def _open_dict(self, factory):
        win = factory(self)
        open_modal(self, win)
        self._refresh_all()

    def _open_group_editor(self):
        self._open_dict(GroupEditorWindow)

    def _open_discwork_editor(self):
        self._open_dict(DiscWorkEditorWindow)

    def _open_student_editor(self):
        self._open_dict(StudentEditorWindow)

    def _open_group_report(self):
        open_modal(self, GroupReportWindow(self))

    def _open_stream_report(self):
        open_modal(self, StreamReportWindow(self))

    def _open_summary_report(self):
        open_modal(self, SummaryReportWindow(self))