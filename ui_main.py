"""Главное окно — витрина управления учебным процессом."""
import tkinter as tk
from tkinter import ttk, messagebox

from database import init_db
from repos import (
    GroupListRepo, GroupRepo, DiscRepo, WorkRepo, StudentRepo, EduRepo,
    group_label, GRADE_TO_LABEL,
)
from ui_utils import fmt_date_ui
from ui_exam import ExamWindow
from ui_dicts import (
    GroupEditorWindow, DiscWorkEditorWindow, StudentEditorWindow,
)

ALL = "…"


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Учёт успеваемости студентов")
        self.geometry("1200x720")
        init_db()

        # фильтры записей
        self._filter_year = None
        self._filter_group = None
        self._filter_sub = None
        self._filter_disc = None
        self._filter_work = None
        self._selected_record_id = None

        self._build_menu()
        self._build_layout()
        self._refresh_all()

    # ---------------- меню ----------------
    def _build_menu(self):
        m = tk.Menu(self)
        fm = tk.Menu(m, tearoff=0)
        fm.add_command(label="Обновить", command=self._refresh_all)
        fm.add_separator()
        fm.add_command(label="Выход", command=self.destroy)
        m.add_cascade(label="Файл", menu=fm)
        self.config(menu=m)

    # ---------------- раскладка ----------------
    def _build_layout(self):
        right = ttk.Frame(self, padding=10, width=280)
        right.pack(side=tk.RIGHT, fill=tk.Y)
        right.pack_propagate(False)

        dict_frame = ttk.LabelFrame(right, text="Справочники", padding=10)
        dict_frame.pack(fill=tk.X)
        for text, cb in [
            ("Справочник групп", self._open_group_editor),
            ("Справочник учебных работ", self._open_discwork_editor),
            ("Список студентов", self._open_student_editor),
        ]:
            ttk.Button(dict_frame, text=text, command=cb,
                       width=27).pack(fill=tk.X, pady=2)

        rep_frame = ttk.LabelFrame(right, text="Отчёты", padding=10)
        rep_frame.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(rep_frame, text="Ведомость по группе",
                   command=self._open_group_report, width=27).pack(
            fill=tk.X, pady=2)
        ttk.Button(rep_frame, text="Сводный отчёт успеваемости",
                   command=self._open_summary_report, width=27).pack(
            fill=tk.X, pady=2)

        # левая область
        left = ttk.Frame(self, padding=10)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        top = ttk.Frame(left)
        top.pack(fill=tk.X)
        ttk.Button(top, text="➕ Добавить сдачу экзамена",
                   command=self._open_add_exam).pack(side=tk.LEFT)

        self._build_filters(left)
        self._build_records(left)

    def _build_filters(self, parent):
        f = ttk.LabelFrame(parent, text="Фильтры", padding=10)
        f.pack(fill=tk.X, pady=(10, 0))

        def mk_combo(row, col, label):
            ttk.Label(f, text=label).grid(row=row, column=col*2,
                                            sticky="w", padx=(0, 4))
            cb = ttk.Combobox(f, state="readonly", width=18)
            cb.grid(row=row, column=col*2 + 1, sticky="w",
                    padx=(0, 12), pady=2)
            return cb

        self.f_year = mk_combo(0, 0, "Год:")
        self.f_group = mk_combo(0, 1, "Группа:")
        self.f_sub = mk_combo(0, 2, "Подгруппа:")
        self.f_disc = mk_combo(1, 0, "Дисциплина:")
        self.f_work = mk_combo(1, 1, "Работа:")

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

    def _build_records(self, parent):
        f = ttk.LabelFrame(parent, text="Записи об успеваемости", padding=10)
        f.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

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
        ttk.Button(tools, text="Обновить",
                   command=self._refresh_all).pack(side=tk.LEFT, padx=5)

        wrap = ttk.Frame(f)
        wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("id", "group", "student", "disc", "work", "grade", "date")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings",
                                  selectmode="browse")
        for c, t, w, a in [
            ("id", "ID", 50, "center"),
            ("group", "Группа", 110, "center"),
            ("student", "Студент", 220, "w"),
            ("disc", "Дисциплина", 180, "w"),
            ("work", "Работа", 180, "w"),
            ("grade", "Оценка", 80, "center"),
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

    # ---------------- данные ----------------
    def _refresh_all(self):
        self._refresh_filter_options(changed=None)
        self._refresh_records()

    def _get_all_records(self):
        return EduRepo.all_joined()

    def _apply_filters(self, records, skip: str | None = None):
        def keep(key):
            return key != skip

        if keep("year") and self._filter_year is not None:
            records = [r for r in records
                       if r["start_year"] == self._filter_year]
        if keep("group") and self._filter_group is not None:
            records = [r for r in records
                       if r["group_list_id"] == self._filter_group]
        if keep("sub") and self._filter_sub is not None:
            records = [r for r in records
                       if r["group_id"] == self._filter_sub]
        if keep("disc") and self._filter_disc is not None:
            records = [r for r in records
                       if r["disc_id"] == self._filter_disc]
        if keep("work") and self._filter_work is not None:
            records = [r for r in records
                       if r["work_id"] == self._filter_work]
        return records

    def _refresh_filter_options(self, changed: str | None):
        all_records = self._get_all_records()

        # startYear
        if changed != "year":
            base = self._apply_filters(all_records, skip="year")
            years = sorted({r["start_year"] for r in base}, reverse=True)
            self.f_year["values"] = [ALL] + [str(y) for y in years]
            if self._filter_year not in years:
                self._filter_year = None
            self.f_year.set(ALL if self._filter_year is None
                            else str(self._filter_year))

        # group
        if changed != "group":
            base = self._apply_filters(all_records, skip="group")
            groups = {}
            for r in base:
                groups[r["group_list_id"]] = r["group_name"]
            labels = [ALL] + [groups[gid] for gid in
                              sorted(groups, key=lambda x: groups[x])]
            self.f_group["values"] = labels
            if self._filter_group not in groups:
                self._filter_group = None
            self.f_group.set(ALL if self._filter_group is None
                             else groups[self._filter_group])

        # subgroup
        if changed != "sub":
            base = self._apply_filters(all_records, skip="sub")
            subs = {}
            for r in base:
                subs[r["group_id"]] = group_label(
                    r["group_name"], r["subgroup_num"])
            labels = [ALL] + list(subs.values())
            self.f_sub["values"] = labels
            if self._filter_sub not in subs:
                self._filter_sub = None
            self.f_sub.set(ALL if self._filter_sub is None
                           else subs[self._filter_sub])

        # discipline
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

        # work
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

    def _on_filter_changed(self, key: str, value, options: dict):
        """Вызывается из bind'ов — обновляет выбранный фильтр."""
        if value == ALL:
            setattr(self, f"_filter_{key}", None)
        else:
            # найти id по метке
            new_val = None
            for vid, lbl in options.items():
                if lbl == value:
                    new_val = vid
                    break
            setattr(self, f"_filter_{key}", new_val)

    # Обёртка: связываем combo с реальными id через словарь
    # (переделываем bind'ы выше, чтобы использовать словарь значений)
    def _refresh_filters(self, changed: str):
        # Считываем новый выбор из combo
        all_records = self._get_all_records()

        if changed == "year":
            v = self.f_year.get()
            self._filter_year = None if v == ALL else int(v)
        elif changed == "group":
            v = self.f_group.get()
            self._filter_group = None
            if v != ALL:
                base = self._apply_filters(all_records, skip="group")
                for r in base:
                    if r["group_name"] == v:
                        self._filter_group = r["group_list_id"]
                        break
        elif changed == "sub":
            v = self.f_sub.get()
            self._filter_sub = None
            if v != ALL:
                base = self._apply_filters(all_records, skip="sub")
                for r in base:
                    if group_label(r["group_name"], r["subgroup_num"]) == v:
                        self._filter_sub = r["group_id"]
                        break
        elif changed == "disc":
            v = self.f_disc.get()
            self._filter_disc = None
            if v != ALL:
                base = self._apply_filters(all_records, skip="disc")
                for r in base:
                    if r["disc_name"] == v:
                        self._filter_disc = r["disc_id"]
                        break
        elif changed == "work":
            v = self.f_work.get()
            self._filter_work = None
            if v != ALL:
                base = self._apply_filters(all_records, skip="work")
                for r in base:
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
                    GRADE_TO_LABEL.get(r["grad"], ""),
                    fmt_date_ui(r["date_grad"]),
                ),
            )
        self._selected_record_id = None
        self.btn_edit.configure(state="disabled")
        self.btn_del.configure(state="disabled")

    def _on_row_select(self, _e=None):
        sel = self.tree.selection()
        self._selected_record_id = int(sel[0]) if sel else None
        state = "normal" if self._selected_record_id else "disabled"
        self.btn_edit.configure(state=state)
        self.btn_del.configure(state=state)

    # ---------------- действия ----------------
    def _open_add_exam(self):
        ExamWindow(self, on_saved=self._refresh_all)

    def _edit_selected(self):
        if not self._selected_record_id:
            return
        ExamWindow(self, record_id=self._selected_record_id,
                   on_saved=self._refresh_all)

    def _delete_selected(self):
        if not self._selected_record_id:
            return
        if not messagebox.askyesno("Подтверждение",
                                    "Удалить запись?"):
            return
        EduRepo.soft_delete(self._selected_record_id)
        self._refresh_all()

    # ---------------- справочники / отчёты ----------------
    def _open_group_editor(self):
        w = GroupEditorWindow(self)
        self.wait_window(w)
        self._refresh_all()

    def _open_discwork_editor(self):
        w = DiscWorkEditorWindow(self)
        self.wait_window(w)
        self._refresh_all()

    def _open_student_editor(self):
        w = StudentEditorWindow(self)
        self.wait_window(w)
        self._refresh_all()

    def _open_group_report(self):
        from ui_reports import GroupReportWindow
        GroupReportWindow(self)

    def _open_summary_report(self):
        from ui_reports import SummaryReportWindow
        SummaryReportWindow(self)