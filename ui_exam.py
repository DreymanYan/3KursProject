"""Модальное окно добавления/редактирования сдачи экзамена."""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from repos import (
    GroupListRepo, GroupRepo, StudentRepo, DiscRepo, WorkRepo, EduRepo,
    group_label, GRADE_LABELS, GRADE_LABEL_TO_CODE, GRADE_TO_LABEL,
)
from ui_utils import CalendarDialog, parse_date_safe

ALL = "…"


class ExamWindow(tk.Toplevel):
    def __init__(self, master, record_id: int | None = None, on_saved=None):
        super().__init__(master)
        self.title("Сдача экзамена")
        self.geometry("780x720")
        self.record_id = record_id
        self.on_saved = on_saved

        self._group_lists_filtered: list = []
        self._subgroups_filtered: list = []
        self._students: list = []
        self._all_discs: list = []
        self._works: list = []

        self._student_id: int | None = None
        self._discipline_id: int | None = None
        self._work_id: int | None = None

        self._build()
        self._reload_refs()
        self._fill_from_record()

        # Модальность
        self.transient(master)
        self.grab_set()

    # ---------------- UI ----------------
    def _build(self) -> None:
        # --- Секция 1: студент ---
        sf = ttk.LabelFrame(self, text="1. Поиск студента", padding=10)
        sf.pack(fill=tk.X, padx=10, pady=6)

        ttk.Label(sf, text="Год:").grid(row=0, column=0, sticky="w")
        self.year_cb = ttk.Combobox(sf, state="readonly", width=10)
        self.year_cb.grid(row=0, column=1, sticky="w", padx=(0, 12))
        self.year_cb.bind("<<ComboboxSelected>>",
                          lambda e: self._on_year_changed())

        ttk.Label(sf, text="Группа:").grid(row=0, column=2, sticky="w")
        self.group_cb = ttk.Combobox(sf, state="readonly", width=22)
        self.group_cb.grid(row=0, column=3, sticky="w", padx=(0, 12))
        self.group_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._on_group_changed())

        ttk.Label(sf, text="Подгруппа:").grid(row=1, column=0,
                                               sticky="w", pady=(5, 0))
        self.sub_cb = ttk.Combobox(sf, state="readonly", width=18)
        self.sub_cb.grid(row=1, column=1, sticky="w",
                          padx=(0, 12), pady=(5, 0))
        self.sub_cb.bind("<<ComboboxSelected>>",
                          lambda e: self._on_subgroup_changed())

        st_wrap = ttk.Frame(sf)
        st_wrap.grid(row=2, column=0, columnspan=4,
                     sticky="ew", pady=(8, 0))
        st_wrap.columnconfigure(0, weight=1)
        self.student_tree = ttk.Treeview(
            st_wrap, columns=("fio", "group"), show="headings",
            height=5, selectmode="browse")
        self.student_tree.heading("fio", text="ФИО")
        self.student_tree.heading("group", text="Группа")
        self.student_tree.column("fio", width=440)
        self.student_tree.column("group", width=160, anchor="center")
        self.student_tree.grid(row=0, column=0, sticky="ew")
        sb = ttk.Scrollbar(st_wrap, orient=tk.VERTICAL,
                            command=self.student_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.student_tree.configure(yscrollcommand=sb.set)
        self.student_tree.bind("<<TreeviewSelect>>",
                                self._on_student_selected)

        # --- Секция 2: работа ---
        wf = ttk.LabelFrame(self, text="2. Поиск работы", padding=10)
        wf.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        inner = ttk.Frame(wf)
        inner.pack(fill=tk.BOTH, expand=True)

        d_frame = ttk.Frame(inner)
        d_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ttk.Label(d_frame, text="Дисциплина:").pack(anchor="w")
        d_wrap = ttk.Frame(d_frame)
        d_wrap.pack(fill=tk.BOTH, expand=True, pady=(2, 0))
        self.disc_tree = ttk.Treeview(
            d_wrap, columns=("name",), show="headings",
            height=5, selectmode="browse")
        self.disc_tree.heading("name", text="Дисциплина")
        self.disc_tree.column("name", width=280)
        self.disc_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb2 = ttk.Scrollbar(d_wrap, orient=tk.VERTICAL,
                             command=self.disc_tree.yview)
        sb2.pack(side=tk.RIGHT, fill=tk.Y)
        self.disc_tree.configure(yscrollcommand=sb2.set)
        self.disc_tree.bind("<<TreeviewSelect>>",
                             self._on_discipline_selected)

        w_frame = ttk.Frame(inner)
        w_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                     padx=(12, 0))
        ttk.Label(w_frame, text="Работа:").pack(anchor="w")
        self.work_cb = ttk.Combobox(w_frame, state="disabled", width=34)
        self.work_cb.pack(fill=tk.X, pady=(2, 0))
        self.work_cb.bind("<<ComboboxSelected>>", self._on_work_selected)

        # --- Секция 3: результат ---
        rf = ttk.LabelFrame(self, text="3. Результат", padding=10)
        rf.pack(fill=tk.X, padx=10, pady=6)

        ttk.Label(rf, text="Оценка:").grid(row=0, column=0, sticky="w")
        self.grade_cb = ttk.Combobox(rf, state="disabled", width=12,
                                      values=GRADE_LABELS)
        self.grade_cb.grid(row=0, column=1, sticky="w", padx=(0, 12))

        ttk.Label(rf, text="Дата сдачи:").grid(row=0, column=2, sticky="w")
        self.date_var = tk.StringVar()
        self.date_entry = ttk.Entry(rf, textvariable=self.date_var,
                                     width=14, state="disabled")
        self.date_entry.grid(row=0, column=3, sticky="w")
        self.date_btn = ttk.Button(rf, text="📅", width=3,
                                    command=self._pick_date,
                                    state="disabled")
        self.date_btn.grid(row=0, column=4, sticky="w", padx=(2, 0))

        ttk.Label(rf, text="Комментарий:").grid(row=1, column=0,
                                                 sticky="w", pady=(6, 0))
        self.note_entry = ttk.Entry(rf, width=60, state="disabled")
        self.note_entry.grid(row=1, column=1, columnspan=4,
                              sticky="ew", padx=(0, 0), pady=(6, 0))
        rf.columnconfigure(3, weight=1)

        # --- Кнопки ---
        btns = ttk.Frame(self, padding=(10, 12))
        btns.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(btns, text="Закрыть",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)

    # ---------------- фильтры секции 1 ----------------
    def _reload_refs(self) -> None:
        years = sorted({gl["startYear"] for gl in GroupListRepo.all()},
                       reverse=True)
        self.year_cb["values"] = [ALL] + [str(y) for y in years]
        self.year_cb.current(0)
        self._on_year_changed()

    def _get_year_filter(self):
        v = self.year_cb.get()
        return None if not v or v == ALL else int(v)

    def _on_year_changed(self) -> None:
        self._refresh_group_options()
        self._refresh_subgroup_options()
        self._refresh_student_list()
        self._clear_selection()

    def _refresh_group_options(self) -> None:
        year = self._get_year_filter()
        group_lists = GroupListRepo.all(order_by="groupName")
        if year is not None:
            group_lists = [gl for gl in group_lists
                           if gl["startYear"] == year]
        self._group_lists_filtered = group_lists
        values = [ALL] + [gl["groupName"] for gl in group_lists]
        self.group_cb["values"] = values
        if self.group_cb.get() not in values:
            self.group_cb.set(ALL)

    def _get_group_list_id(self):
        v = self.group_cb.get()
        if not v or v == ALL:
            return None
        for gl in self._group_lists_filtered:
            if gl["groupName"] == v:
                return gl["id"]
        return None

    def _on_group_changed(self) -> None:
        self._refresh_subgroup_options()
        self._refresh_student_list()
        self._clear_selection()

    def _refresh_subgroup_options(self) -> None:
        gl_id = self._get_group_list_id()
        if gl_id is None:
            self._subgroups_filtered = []
            self.sub_cb["values"] = [ALL]
            self.sub_cb.set(ALL)
            return
        subs = GroupRepo.by_group_list(gl_id)
        self._subgroups_filtered = subs
        labels = [ALL]
        for s in subs:
            labels.append("(без подгрупп)" if s["subgroupNumber"] == 0
                          else f"Подгруппа {s['subgroupNumber']}")
        self.sub_cb["values"] = labels
        if self.sub_cb.get() not in labels:
            self.sub_cb.set(ALL)

    def _get_subgroup_id(self):
        v = self.sub_cb.get()
        if not v or v == ALL:
            return None
        for s in self._subgroups_filtered:
            expected = ("(без подгрупп)" if s["subgroupNumber"] == 0
                        else f"Подгруппа {s['subgroupNumber']}")
            if expected == v:
                return s["id"]
        return None

    def _on_subgroup_changed(self) -> None:
        self._refresh_student_list()
        self._clear_selection()

    def _refresh_student_list(self) -> None:
        year = self._get_year_filter()
        gl_id = self._get_group_list_id()
        sub_id = self._get_subgroup_id()

        students = StudentRepo.all_full()
        if year is not None:
            students = [s for s in students
                        if s["startYear"] == year]
        if gl_id is not None:
            students = [s for s in students
                        if s["group_list_id"] == gl_id]
        if sub_id is not None:
            students = [s for s in students
                        if s["subgroup_id"] == sub_id]
        self._students = students

        for iid in self.student_tree.get_children():
            self.student_tree.delete(iid)
        for s in students:
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            self.student_tree.insert(
                "", tk.END, iid=s["id"],
                values=(fio, group_label(s["groupName"],
                                          s["subgroupNumber"])))

    def _clear_selection(self) -> None:
        self._student_id = None
        for iid in self.student_tree.selection():
            self.student_tree.selection_remove(iid)
        self._reset_work_section()

    # ---------------- студент ----------------
    def _on_student_selected(self, _e=None) -> None:
        sel = self.student_tree.selection()
        if not sel:
            self._student_id = None
            self._reset_work_section()
            return
        self._student_id = int(sel[0])
        self._load_disciplines()

    def _load_disciplines(self) -> None:
        self._all_discs = DiscRepo.all(order_by="discName")
        for iid in self.disc_tree.get_children():
            self.disc_tree.delete(iid)
        for d in self._all_discs:
            self.disc_tree.insert("", tk.END, iid=d["id"],
                                   values=(d["discName"],))
        self._reset_work_section(keep_disc=True)

    def _reset_work_section(self, keep_disc: bool = False) -> None:
        self._discipline_id = None
        self._work_id = None
        self._works = []
        if not keep_disc:
            for iid in self.disc_tree.get_children():
                self.disc_tree.delete(iid)
        for iid in self.disc_tree.selection():
            self.disc_tree.selection_remove(iid)
        self.work_cb["values"] = []
        self.work_cb.set("")
        self.work_cb.configure(state="disabled")
        self._disable_result()

    def _on_discipline_selected(self, _e=None) -> None:
        sel = self.disc_tree.selection()
        if not sel:
            self._discipline_id = None
            self.work_cb["values"] = []
            self.work_cb.set("")
            self.work_cb.configure(state="disabled")
            self._disable_result()
            return
        self._discipline_id = int(sel[0])
        self._works = WorkRepo.by_disc(self._discipline_id)
        self.work_cb["values"] = [w["workName"] for w in self._works]
        self.work_cb.set("")
        self.work_cb.configure(state="readonly")
        self._disable_result()

    def _on_work_selected(self, _e=None) -> None:
        idx = self.work_cb.current()
        if idx < 0:
            self._work_id = None
            self._disable_result()
            return
        self._work_id = self._works[idx]["id"]
        self._enable_result()
        self._load_existing_if_any()

    # ---------------- результат ----------------
    def _enable_result(self) -> None:
        self.grade_cb.configure(state="readonly")
        self.date_entry.configure(state="normal")
        self.date_btn.configure(state="normal")
        self.note_entry.configure(state="normal")

    def _disable_result(self) -> None:
        self.grade_cb.configure(state="disabled")
        self.date_entry.configure(state="disabled")
        self.date_btn.configure(state="disabled")
        self.note_entry.configure(state="disabled")
        self.grade_cb.set("")
        self.date_var.set("")
        self.note_entry.delete(0, tk.END)

    def _pick_date(self) -> None:
        dlg = CalendarDialog(self, self.date_var.get() or None)
        if dlg.result:
            self.date_var.set(dlg.result)

    def _load_existing_if_any(self) -> None:
        if self._student_id is None or self._work_id is None:
            return
        rec = EduRepo.find(self._student_id, self._work_id)
        if rec:
            self.record_id = rec["id"]
            self._apply_record(rec)
        else:
            self.record_id = None
            self.grade_cb.set("")
            self.date_var.set(datetime.now().strftime("%Y-%m-%d"))
            self.note_entry.delete(0, tk.END)

    def _apply_record(self, rec) -> None:
        self.grade_cb.set(GRADE_TO_LABEL.get(rec.get("grad"), ""))
        self.date_var.set(rec.get("dateGrad") or "")
        self.note_entry.delete(0, tk.END)
        if rec.get("note"):
            self.note_entry.insert(0, rec["note"])

    # ---------------- prefill (edit mode) ----------------
    def _fill_from_record(self) -> None:
        if self.record_id is None:
            return
        rec = EduRepo.get(self.record_id)
        if not rec:
            return
        all_students = StudentRepo.all_full()
        student = next((s for s in all_students
                        if s["id"] == rec["student_id"]), None)
        work = next((w for w in WorkRepo.all()
                     if w["id"] == rec["work_id"]), None)
        if not student or not work:
            return

        # year
        year_vals = list(self.year_cb["values"])
        try:
            self.year_cb.current(year_vals.index(str(student["startYear"])))
            self._on_year_changed()
        except ValueError:
            pass

        # group
        gl = next((g for g in self._group_lists_filtered
                    if g["id"] == student["group_list_id"]), None)
        if gl:
            try:
                self.group_cb.current(
                    list(self.group_cb["values"]).index(gl["groupName"]))
                self._on_group_changed()
            except ValueError:
                pass

        # subgroup
        sub_lbl = ("(без подгрупп)" if student["subgroupNumber"] == 0
                   else f"Подгруппа {student['subgroupNumber']}")
        try:
            self.sub_cb.current(
                list(self.sub_cb["values"]).index(sub_lbl))
            self._on_subgroup_changed()
        except ValueError:
            pass

        # student
        if self.student_tree.exists(str(student["id"])):
            self.student_tree.selection_set(str(student["id"]))
            self._student_id = student["id"]
            self._load_disciplines()

        # discipline
        if self.disc_tree.exists(str(work["disc_id"])):
            self.disc_tree.selection_set(str(work["disc_id"]))
            self._on_discipline_selected()

        # work
        try:
            self.work_cb.current(
                list(self.work_cb["values"]).index(work["workName"]))
            self._on_work_selected()
        except ValueError:
            pass

        self._apply_record(rec)

    # ---------------- сохранение ----------------
    def _save(self) -> None:
        if self._student_id is None:
            messagebox.showwarning("Внимание", "Выберите студента")
            return
        if self._work_id is None:
            messagebox.showwarning("Внимание", "Выберите работу")
            return

        grade_label = self.grade_cb.get().strip()
        if not grade_label:
            messagebox.showwarning("Внимание", "Укажите оценку")
            return
        grad = GRADE_LABEL_TO_CODE[grade_label]

        date_raw = self.date_var.get().strip()
        iso = parse_date_safe(date_raw) if date_raw else None
        if not iso:
            messagebox.showwarning("Внимание", "Укажите дату сдачи")
            return

        note = self.note_entry.get().strip()

        # Защита от дублей при редактировании (не своя запись)
        existing = EduRepo.find(self._student_id, self._work_id)
        if existing and existing["id"] != self.record_id:
            messagebox.showerror(
                "Ошибка",
                "Сдача этой работы этим студентом уже существует",
            )
            return

        try:
            if self.record_id:
                EduRepo.update(self.record_id, self._student_id,
                                self._work_id, grad, iso, note)
            else:
                EduRepo.create(self._student_id, self._work_id,
                                grad, iso, note)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return

        if self.on_saved:
            self.on_saved()
        self.destroy()