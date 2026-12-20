"""Окно добавления/редактирования сдачи экзамена с прогрессивными фильтрами."""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from repos import (
    GroupListRepo, GroupRepo, StudentRepo,
    DiscRepo, WorkRepo, EduRepo,
    group_label, GRADE_LABELS, GRADE_LABEL_TO_CODE,
    GRADE_TO_LABEL,
)
from ui_utils import CalendarDialog, parse_date_safe


ALL = "…"


class ExamWindow(tk.Toplevel):
    def __init__(self, master, record_id: int | None = None,
                 on_saved=None):
        super().__init__(master)
        self.title("Сдача экзамена")
        self.geometry("720x680")
        self.record_id = record_id
        self.on_saved = on_saved

        self._all_group_lists = []
        self._all_groups = []
        self._students = []
        self._all_discs = []
        self._works = []

        self._student_id: int | None = None
        self._work_id: int | None = None

        self._build()
        self._reload_refs()
        self._fill_from_record()

    # ---------------- построение ----------------
    def _build(self) -> None:
        # Секция 1: фильтр по студенту
        sf = ttk.LabelFrame(self, text="1. Поиск студента", padding=10)
        sf.pack(fill=tk.X, padx=10, pady=6)

        ttk.Label(sf, text="Год зачисления:").grid(row=0, column=0, sticky="w")
        self.year_cb = ttk.Combobox(sf, state="readonly", width=15)
        self.year_cb.grid(row=0, column=1, sticky="w", padx=5)
        self.year_cb.bind("<<ComboboxSelected>>", lambda e: self._on_year())

        ttk.Label(sf, text="Группа:").grid(row=0, column=2, sticky="w", padx=(15, 0))
        self.group_cb = ttk.Combobox(sf, state="readonly", width=22)
        self.group_cb.grid(row=0, column=3, sticky="w", padx=5)
        self.group_cb.bind("<<ComboboxSelected>>", lambda e: self._on_group())

        ttk.Label(sf, text="Подгруппа:").grid(row=1, column=0, sticky="w", pady=(5, 0))
        self.sub_cb = ttk.Combobox(sf, state="readonly", width=15)
        self.sub_cb.grid(row=1, column=1, sticky="w", padx=5, pady=(5, 0))
        self.sub_cb.bind("<<ComboboxSelected>>", lambda e: self._on_subgroup())

        # Список студентов
        ttk.Label(sf, text="Студенты:").grid(row=2, column=0, sticky="w", pady=(8, 0))
        st_container = ttk.Frame(sf)
        st_container.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(2, 0))
        st_container.columnconfigure(0, weight=1)

        cols = ("fio", "group")
        self.student_tree = ttk.Treeview(
            st_container, columns=cols, show="headings", height=6)
        self.student_tree.heading("fio", text="ФИО")
        self.student_tree.heading("group", text="Группа")
        self.student_tree.column("fio", width=340)
        self.student_tree.column("group", width=140, anchor="center")
        self.student_tree.grid(row=0, column=0, sticky="ew")
        sb = ttk.Scrollbar(st_container, orient=tk.VERTICAL,
                           command=self.student_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.student_tree.configure(yscrollcommand=sb.set)
        self.student_tree.bind("<<TreeviewSelect>>", self._on_student())

        # Секция 2: работа
        wf = ttk.LabelFrame(self, text="2. Поиск работы", padding=10)
        wf.pack(fill=tk.X, padx=10, pady=6)

        ttk.Label(wf, text="Дисциплина:").grid(row=0, column=0, sticky="w")
        self.disc_cb = ttk.Combobox(wf, state="disabled", width=32)
        self.disc_cb.grid(row=0, column=1, sticky="w", padx=5)
        self.disc_cb.bind("<<ComboboxSelected>>", lambda e: self._on_disc())

        ttk.Label(wf, text="Работа:").grid(row=0, column=2, sticky="w", padx=(15, 0))
        self.work_cb = ttk.Combobox(wf, state="disabled", width=32)
        self.work_cb.grid(row=0, column=3, sticky="w", padx=5)
        self.work_cb.bind("<<ComboboxSelected>>", lambda e: self._on_work())

        # Секция 3: результаты
        rf = ttk.LabelFrame(self, text="3. Результат", padding=10)
        rf.pack(fill=tk.X, padx=10, pady=6)

        ttk.Label(rf, text="Оценка:").grid(row=0, column=0, sticky="w")
        self.grade_cb = ttk.Combobox(rf, state="disabled", width=12,
                                     values=GRADE_LABELS)
        self.grade_cb.grid(row=0, column=1, sticky="w", padx=5)

        ttk.Label(rf, text="Дата сдачи:").grid(row=0, column=2, sticky="w", padx=(15, 0))
        self.date_var = tk.StringVar()
        self.date_entry = ttk.Entry(rf, textvariable=self.date_var,
                                     width=14, state="disabled")
        self.date_entry.grid(row=0, column=3, sticky="w", padx=5)
        self.date_btn = ttk.Button(rf, text="📅", width=3,
                                    command=self._pick_date, state="disabled")
        self.date_btn.grid(row=0, column=4, sticky="w")

        ttk.Label(rf, text="Комментарий:").grid(row=1, column=0, sticky="w", pady=(5, 0))
        self.note_entry = ttk.Entry(rf, width=60, state="disabled")
        self.note_entry.grid(row=1, column=1, columnspan=4,
                              sticky="ew", padx=5, pady=(5, 0))
        rf.columnconfigure(3, weight=1)

        # Кнопки
        btns = ttk.Frame(self, padding=(10, 12))
        btns.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(btns, text="Закрыть",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)

    def _on_student(self):
        def handler(_e=None):
            sel = self.student_tree.selection()
            if not sel:
                return
            self._student_id = int(sel[0])
            # активируем дисциплину
            self.disc_cb.configure(state="readonly")
            self._load_discs()
            self._check_load_existing()
        return handler

    # ---------------- данные ----------------
    def _reload_refs(self) -> None:
        self._all_group_lists = GroupListRepo.all(order_by="startYear, groupName")
        self._all_groups = GroupRepo.all_full()
        self._all_discs = DiscRepo.all(order_by="discName")
        self._refresh_years()

    def _refresh_years(self) -> None:
        years = sorted({gl["startYear"] for gl in self._all_group_lists},
                       reverse=True)
        self.year_cb["values"] = [ALL] + [str(y) for y in years]
        if not self.year_cb.get():
            self.year_cb.current(0)
        self._on_year()

    def _on_year(self) -> None:
        y = self.year_cb.get()
        year_val = None if (not y or y == ALL) else int(y)
        gls = [gl for gl in self._all_group_lists
               if year_val is None or gl["startYear"] == year_val]
        self.group_cb["values"] = [ALL] + [gl["groupName"] for gl in gls]
        self._group_lists_view = gls
        self.group_cb.current(0)
        self._on_group()

    def _on_group(self) -> None:
        idx = self.group_cb.current() - 1
        gl_id = (self._group_lists_view[idx]["id"]
                 if 0 <= idx < len(self._group_lists_view) else None)
        groups = [g for g in self._all_groups
                  if gl_id is None or g["group_id"] == gl_id]
        self._groups_view = groups
        labels = [ALL]
        for g in groups:
            if g["subgroupNumber"] == 0:
                labels.append(f"{g['groupName']} (без подгрупп)")
            else:
                labels.append(f"{g['groupName']}/{g['subgroupNumber']}")
        self.sub_cb["values"] = labels
        self.sub_cb.current(0)
        self._on_subgroup()

    def _on_subgroup(self) -> None:
        idx = self.sub_cb.current() - 1
        subgroup_id = (self._groups_view[idx]["id"]
                       if 0 <= idx < len(self._groups_view) else None)
        students = StudentRepo.all_full()
        if subgroup_id is not None:
            students = [s for s in students if s["subgroup_id"] == subgroup_id]
        self._students = students

        for iid in self.student_tree.get_children():
            self.student_tree.delete(iid)
        for s in students:
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            g_label = group_label(s["groupName"], s["subgroupNumber"])
            self.student_tree.insert("", tk.END, iid=s["id"],
                                     values=(fio, g_label))

        self._student_id = None
        self.disc_cb.set("")
        self.disc_cb.configure(state="disabled")
        self.work_cb.set("")
        self.work_cb.configure(state="disabled")
        self._lock_result_fields(True)

    def _load_discs(self) -> None:
        self.disc_cb["values"] = [ALL] + [d["discName"] for d in self._all_discs]
        if not self.disc_cb.get():
            self.disc_cb.current(0)
        self._on_disc()

    def _on_disc(self) -> None:
        idx = self.disc_cb.current() - 1
        if idx >= 0:
            disc = self._all_discs[idx]
            works = WorkRepo.by_disc(disc["id"])
        else:
            works = []
        self._works = works
        self.work_cb["values"] = [ALL] + [w["workName"] for w in works]
        self.work_cb.current(0)
        self._on_work()

    def _on_work(self) -> None:
        idx = self.work_cb.current() - 1
        self._work_id = (self._works[idx]["id"]
                         if 0 <= idx < len(self._works) else None)
        if self._work_id is not None:
            self._lock_result_fields(False)
            self._check_load_existing()
        else:
            self._lock_result_fields(True)

    def _lock_result_fields(self, lock: bool) -> None:
        state = "disabled" if lock else "normal"
        self.grade_cb.configure(state=state)
        self.date_entry.configure(state=state)
        self.date_btn.configure(state=state)
        self.note_entry.configure(state=state)

    def _pick_date(self) -> None:
        dlg = CalendarDialog(self, self.date_var.get() or None)
        if dlg.result:
            self.date_var.set(dlg.result)

    def _check_load_existing(self) -> None:
        if self._student_id is None or self._work_id is None:
            return
        rec = EduRepo.find(self._student_id, self._work_id)
        if rec and (self.record_id is None or rec["id"] != self.record_id):
            self.record_id = rec["id"]
        if rec:
            self._apply_record(rec)
        else:
            self.record_id = None
            self.grade_cb.set("")
            self.date_var.set(datetime.now().strftime("%Y-%m-%d"))
            self.note_entry.delete(0, tk.END)

    def _apply_record(self, rec) -> None:
        label = GRADE_TO_LABEL.get(rec.get("grad"), "")
        self.grade_cb.set(label)
        self.date_var.set(rec.get("dateGrad") or "")
        self.note_entry.delete(0, tk.END)
        if rec.get("note"):
            self.note_entry.insert(0, rec["note"])

    def _fill_from_record(self) -> None:
        if self.record_id is None:
            return
        rec = EduRepo.get(self.record_id)
        if not rec:
            return
        student = next((s for s in StudentRepo.all_full()
                        if s["id"] == rec["student_id"]), None)
        work = next((w for w in WorkRepo.all()
                     if w["id"] == rec["work_id"]), None)
        if not student or not work:
            return

        # Устанавливаем startYear / group / subgroup
        gl = GroupListRepo.get(next(
            (g["group_id"] for g in self._all_groups
             if g["id"] == student["group_id"]), None))
        if gl:
            try:
                y_idx = self.year_cb["values"].index(str(gl["startYear"]))
                self.year_cb.current(y_idx)
                self._on_year()
            except ValueError:
                pass
            try:
                g_idx = [x["id"] for x in self._group_lists_view].index(gl["id"])
                self.group_cb.current(g_idx + 1)
                self._on_group()
            except ValueError:
                pass
            try:
                sub_idx = [x["id"] for x in self._groups_view].index(
                    student["group_id"])
                self.sub_cb.current(sub_idx + 1)
                self._on_subgroup()
            except ValueError:
                pass

        # Выбор студента
        if self.student_tree.exists(str(rec["student_id"])):
            self.student_tree.selection_set(str(rec["student_id"]))
            self._student_id = rec["student_id"]
            self.disc_cb.configure(state="readonly")
            self._load_discs()

        # Выбор дисциплины + работы
        try:
            d_idx = [d["id"] for d in self._all_discs].index(work["disc_id"])
            self.disc_cb.current(d_idx + 1)
            self._on_disc()
            w_idx = [w["id"] for w in self._works].index(work["id"])
            self.work_cb.current(w_idx + 1)
            self._work_id = work["id"]
            self._on_work()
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
        if date_raw and iso is None:
            messagebox.showerror("Ошибка",
                                  "Дата должна быть в формате YYYY-MM-DD")
            return

        note = self.note_entry.get().strip()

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