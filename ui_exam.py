"""Модальное окно добавления/редактирования сдачи экзамена."""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from repos import (
    GroupListRepo, GroupRepo, StudentRepo, DiscRepo, WorkRepo, EduRepo,
    group_label, GRADE_LABELS, GRADE_LABEL_TO_CODE, GRADE_TO_LABEL,
)
from ui_utils import CalendarDialog, parse_date_safe, fmt_date_ui

ALL = "…"


class ExamWindow(tk.Toplevel):
    def __init__(self, master, record_id: int | None = None, on_saved=None):
        super().__init__(master)
        self.title("Сдача экзамена")
        self.geometry("880x820")
        self.record_id = record_id
        self.on_saved = on_saved

        # Данные фильтров
        self._group_lists_filtered: list = []
        self._subgroups_filtered: list = []
        self._students: list = []
        self._all_discs: list = []
        self._works: list = []

        # Текущее состояние выбора
        self._student_id: int | None = None
        self._discipline_id: int | None = None
        self._work_id: int | None = None

        # Защита от срабатывания обработчиков при программном заполнении
        self._loading = True

        # Кэш данных редактируемой записи (для заголовка)
        self._record_data = None
        if record_id is not None:
            self._record_data = EduRepo.get_joined(record_id)

        self._build()
        self._update_header()
        self._reload_refs()

        if record_id is not None:
            self._fill_from_record()
        else:
            self._loading = False

    # ---------------- заголовок ----------------
    def _update_header(self) -> None:
        if self._record_data:
            r = self._record_data
            text = (f"Редактирование сдачи работы «{r['work_name']}» "
                    f"по дисциплине «{r['disc_name']}» "
                    f"для студента {r['student_fio']}")
        else:
            text = "Регистрация новой сдачи учебной работы"
        self.header_lbl.configure(text=text)

    # ---------------- UI ----------------
    def _build(self) -> None:
        outer = ttk.Frame(self)
        outer.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.header_lbl = ttk.Label(
            outer, font=("TkDefaultFont", 11, "bold"),
            wraplength=840, justify="left")
        self.header_lbl.pack(anchor="w", pady=(0, 10))

        # --- Секция 1: студент ---
        sf = ttk.LabelFrame(outer, text="1. Поиск студента", padding=10)
        sf.pack(fill=tk.X, pady=6)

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
        self.sub_cb = ttk.Combobox(sf, state="readonly", width=22)
        self.sub_cb.grid(row=1, column=1, columnspan=3, sticky="w",
                          padx=(0, 12), pady=(5, 0))
        self.sub_cb.bind("<<ComboboxSelected>>",
                          lambda e: self._on_subgroup_changed())

        st_wrap = ttk.Frame(sf)
        st_wrap.grid(row=2, column=0, columnspan=4, sticky="ew",
                     pady=(8, 0))
        st_wrap.columnconfigure(0, weight=1)
        self.student_tree = ttk.Treeview(
            st_wrap, columns=("fio", "group"), show="headings",
            height=5, selectmode="browse")
        self.student_tree.heading("fio", text="ФИО")
        self.student_tree.heading("group", text="Группа")
        self.student_tree.column("fio", width=460)
        self.student_tree.column("group", width=170, anchor="center")
        self.student_tree.grid(row=0, column=0, sticky="ew")
        sb = ttk.Scrollbar(st_wrap, orient=tk.VERTICAL,
                            command=self.student_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.student_tree.configure(yscrollcommand=sb.set)
        self.student_tree.bind("<<TreeviewSelect>>",
                                self._on_student_selected)

        # --- Секция 2: работа ---
        wf = ttk.LabelFrame(outer, text="2. Поиск работы", padding=10)
        wf.pack(fill=tk.BOTH, expand=True, pady=6)

        inner = ttk.Frame(wf)
        inner.pack(fill=tk.BOTH, expand=True)

        # Левая часть: курс + дисциплина
        d_frame = ttk.Frame(inner)
        d_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(d_frame, text="Курс:").pack(anchor="w")
        self.course_cb = ttk.Combobox(d_frame, state="readonly", width=10)
        self.course_cb.pack(anchor="w", pady=(0, 6))
        self.course_cb.bind("<<ComboboxSelected>>",
                             lambda e: self._on_course_changed())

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

        # Правая часть: работа
        w_frame = ttk.Frame(inner)
        w_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                     padx=(12, 0))
        ttk.Label(w_frame, text="Работа:").pack(anchor="w")
        self.work_cb = ttk.Combobox(w_frame, state="disabled", width=34)
        self.work_cb.pack(fill=tk.X, pady=(2, 0))
        self.work_cb.bind("<<ComboboxSelected>>", self._on_work_selected)

        # --- Секция 3: результат ---
        rf = ttk.LabelFrame(outer, text="3. Результат", padding=10)
        rf.pack(fill=tk.X, pady=6)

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
                              sticky="ew", pady=(6, 0))
        rf.columnconfigure(3, weight=1)

        btns = ttk.Frame(outer)
        btns.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Закрыть",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)

    # ---------------- данные / фильтры ----------------
    def _reload_refs(self) -> None:
        """Первичное заполнение всех списков (вызывается из __init__)."""
        years = sorted({gl["startYear"] for gl in GroupListRepo.all()},
                       reverse=True)
        self.year_cb["values"] = [ALL] + [str(y) for y in years]
        self.year_cb.current(0)

        self._refresh_group_options()
        self._refresh_subgroup_options()
        self._refresh_student_list()
        self._refresh_disciplines()

    def _get_year_filter(self):
        v = self.year_cb.get()
        return None if not v or v == ALL else int(v)

    def _get_group_list_id(self):
        v = self.group_cb.get()
        if not v or v == ALL:
            return None
        for gl in self._group_lists_filtered:
            if gl["groupName"] == v:
                return gl["id"]
        return None

    def _label_for_subgroup(self, subgroup_row) -> str:
        """Отображаемая метка подгруппы (используется в sub_cb)."""
        if subgroup_row["subgroupNumber"] == 0:
            is_split = GroupRepo.is_split(subgroup_row["group_id"])
            return "(без подгруппы)" if is_split else "(без подгрупп)"
        return f"Подгруппа {subgroup_row['subgroupNumber']}"

    def _subgroup_label_for_student(self, student) -> str:
        """Метка подгруппы по данным студента (у него group_list_id)."""
        if student["subgroupNumber"] > 0:
            return f"Подгруппа {student['subgroupNumber']}"
        is_split = GroupRepo.is_split(student["group_list_id"])
        return "(без подгруппы)" if is_split else "(без подгрупп)"

    def _get_selected_subgroup(self):
        v = self.sub_cb.get()
        if not v or v == ALL:
            return None
        for s in self._subgroups_filtered:
            if self._label_for_subgroup(s) == v:
                return s
        return None

    # ---------------- refresh списков ----------------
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

    def _refresh_subgroup_options(self) -> None:
        gl_id = self._get_group_list_id()
        if gl_id is None:
            self._subgroups_filtered = []
            self.sub_cb["values"] = [ALL]
            self.sub_cb.set(ALL)
            return
        subs = GroupRepo.by_group_list(gl_id)
        self._subgroups_filtered = subs
        labels = [ALL] + [self._label_for_subgroup(s) for s in subs]
        self.sub_cb["values"] = labels
        if self.sub_cb.get() not in labels:
            self.sub_cb.set(ALL)

    def _refresh_student_list(self) -> None:
        year = self._get_year_filter()
        gl_id = self._get_group_list_id()
        sub = self._get_selected_subgroup()

        students = StudentRepo.all_full()
        if year is not None:
            students = [s for s in students if s["startYear"] == year]
        if gl_id is not None:
            students = [s for s in students
                        if s["group_list_id"] == gl_id]
        if sub is not None:
            students = [s for s in students
                        if s["subgroup_id"] == sub["id"]]
        self._students = students

        for iid in self.student_tree.get_children():
            self.student_tree.delete(iid)
        for s in students:
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            self.student_tree.insert(
                "", tk.END, iid=str(s["id"]),
                values=(fio, group_label(s["groupName"],
                                          s["subgroupNumber"])))

    def _refresh_disciplines(self) -> None:
        """Заполняет курс-фильтр и перестраивает disc_tree."""
        self._all_discs = DiscRepo.all(order_by="discName")
        years = sorted({d["stageYear"] for d in self._all_discs})
        self.course_cb["values"] = [ALL] + [str(y) for y in years]
        self.course_cb.set(ALL)
        self._apply_course_filter()

    def _apply_course_filter(self) -> None:
        """Перестраивает disc_tree с учётом course_cb (без сброса выбора)."""
        v = self.course_cb.get()
        course = None if not v or v == ALL else int(v)
        filtered = self._all_discs
        if course is not None:
            filtered = [d for d in filtered if d["stageYear"] == course]

        for iid in self.disc_tree.get_children():
            self.disc_tree.delete(iid)
        for d in filtered:
            self.disc_tree.insert("", tk.END, iid=str(d["id"]),
                                    values=(d["discName"],))

    # ---------------- обработчики секции 1 ----------------
    def _on_year_changed(self) -> None:
        if self._loading:
            return
        self._refresh_group_options()
        self._refresh_subgroup_options()
        self._refresh_student_list()
        self._clear_student_selection()

    def _on_group_changed(self) -> None:
        if self._loading:
            return
        self._refresh_subgroup_options()
        self._refresh_student_list()
        self._clear_student_selection()

    def _on_subgroup_changed(self) -> None:
        if self._loading:
            return
        self._refresh_student_list()
        self._clear_student_selection()

    def _clear_student_selection(self) -> None:
        self._student_id = None
        self.record_id = None
        for iid in self.student_tree.selection():
            self.student_tree.selection_remove(iid)
        self._reset_work_selection()

    def _on_student_selected(self, _e=None) -> None:
        if self._loading:
            return
        sel = self.student_tree.selection()
        if not sel:
            self._student_id = None
            self._reset_work_selection()
            return
        new_id = int(sel[0])
        # Защита: пользователь кликнул на уже выбранного студента —
        # не сбрасываем состояние (иначе потеряем дисциплину/работу/оценку)
        if new_id == self._student_id and self._work_id is not None:
            return
        self._student_id = new_id
        self.record_id = None  # смена студента = новый выбор
        self._reset_work_selection()

    # ---------------- обработчики секции 2 ----------------
    def _on_course_changed(self) -> None:
        if self._loading:
            return
        self._apply_course_filter()
        # сброс выбранной дисциплины и работы
        self._discipline_id = None
        self._work_id = None
        self._works = []
        self.record_id = None
        for iid in self.disc_tree.selection():
            self.disc_tree.selection_remove(iid)
        self.work_cb["values"] = []
        self.work_cb.set("")
        self.work_cb.configure(state="disabled")
        self._disable_result()

    def _on_discipline_selected(self, _e=None) -> None:
        if self._loading:
            return
        sel = self.disc_tree.selection()
        if not sel:
            self._discipline_id = None
            self._work_id = None
            self._works = []
            self.work_cb["values"] = []
            self.work_cb.set("")
            self.work_cb.configure(state="disabled")
            self._disable_result()
            return
        new_id = int(sel[0])
        # Защита: та же дисциплина и работа уже выбрана — не сбрасываем
        if new_id == self._discipline_id and self._work_id is not None:
            return
        self._discipline_id = new_id
        self.record_id = None
        self._works = WorkRepo.by_disc(new_id)
        self.work_cb["values"] = [w["workName"] for w in self._works]
        self.work_cb.set("")
        self.work_cb.configure(state="readonly")
        self._work_id = None
        self._disable_result()

    def _on_work_selected(self, _e=None) -> None:
        if self._loading:
            return
        v = self.work_cb.get()
        if not v:
            self._work_id = None
            self._disable_result()
            return
        # Найти работу по имени
        work = next((w for w in self._works if w["workName"] == v), None)
        if work is None:
            self._work_id = None
            self._disable_result()
            return
        new_id = work["id"]
        # Защита: та же работа — не перезагружаем
        if new_id == self._work_id:
            return
        self._work_id = new_id
        self.record_id = None
        self._enable_result()
        self._load_existing_if_any()

    # ---------------- утилиты ----------------
    def _reset_work_selection(self) -> None:
        """Сбрасывает выбор дисциплины/работы и поле результата."""
        self._discipline_id = None
        self._work_id = None
        self._works = []
        for iid in self.disc_tree.selection():
            self.disc_tree.selection_remove(iid)
        self.work_cb["values"] = []
        self.work_cb.set("")
        self.work_cb.configure(state="disabled")
        self._disable_result()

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
            self.date_var.set(datetime.now().strftime("%d.%m.%Y"))
            self.note_entry.delete(0, tk.END)

    def _apply_record(self, rec) -> None:
        self.grade_cb.set(GRADE_TO_LABEL.get(rec.get("grad"), ""))
        iso = rec.get("dateGrad") or ""
        self.date_var.set(fmt_date_ui(iso) if iso else "")
        self.note_entry.delete(0, tk.END)
        if rec.get("note"):
            self.note_entry.insert(0, rec["note"])

    # ---------------- заполнение из записи ----------------
    def _fill_from_record(self) -> None:
        """Заполняет ВСЕ поля формы из редактируемой записи.

        Не зависит от <<ComboboxSelected>>/<<TreeviewSelect>>: программные
        current(idx) и selection_set НЕ эмитируют события в Tkinter, поэтому
        состояние сохраняется. Все ключевые id устанавливаются вручную.
        """
        try:
            if self.record_id is None:
                return
            rec = EduRepo.get(self.record_id)
            if not rec:
                return

            # --- 1. Студент: год / группа / подгруппа / ФИО ---
            all_students = StudentRepo.all_full()
            student = next(
                (s for s in all_students if s["id"] == rec["student_id"]),
                None)
            if not student:
                return

            # Год
            year_values = list(self.year_cb["values"])
            try:
                idx = year_values.index(str(student["startYear"]))
                self.year_cb.current(idx)  # устанавливает и текст, и индекс
            except ValueError:
                return

            # Группа (список уже отфильтрован по году)
            self._refresh_group_options()
            group_values = list(self.group_cb["values"])
            try:
                idx = group_values.index(student["groupName"])
                self.group_cb.current(idx)
            except ValueError:
                return

            # Подгруппа
            self._refresh_subgroup_options()
            target_lbl = self._subgroup_label_for_student(student)
            sub_values = list(self.sub_cb["values"])
            try:
                idx = sub_values.index(target_lbl)
                self.sub_cb.current(idx)
            except ValueError:
                return

            # Список студентов для группы/подгруппы
            self._refresh_student_list()

            sid = str(student["id"])
            if not self.student_tree.exists(sid):
                return
            self.student_tree.selection_set(sid)
            self.student_tree.see(sid)
            self._student_id = student["id"]

            # --- 2. Дисциплина ---
            work = WorkRepo.get(rec["work_id"])
            if not work:
                return
            disc = DiscRepo.get(work["disc_id"])
            if not disc:
                return

            # Курс (для визуального соответствия)
            course_str = str(disc["stageYear"])
            if course_str in self.course_cb["values"]:
                self.course_cb.set(course_str)
                self._apply_course_filter()

            # Выделить дисциплину в списке (он уже отфильтрован по курсу)
            did = str(work["disc_id"])
            if self.disc_tree.exists(did):
                self.disc_tree.selection_set(did)
                self.disc_tree.see(did)
            self._discipline_id = work["disc_id"]

            # --- 3. Работа ---
            self._works = WorkRepo.by_disc(work["disc_id"])
            self.work_cb["values"] = [w["workName"] for w in self._works]
            self.work_cb.configure(state="readonly")

            work_values = list(self.work_cb["values"])
            try:
                idx = work_values.index(work["workName"])
                self.work_cb.current(idx)
            except ValueError:
                return
            self._work_id = work["id"]

            # --- 4. Поля результата ---
            self._enable_result()
            self._apply_record(rec)
        finally:
            self._loading = False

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

        # Проверка дублей: если пара (студент, работа) уже есть — и это
        # не наш текущий record_id — ошибка.
        existing = EduRepo.find(self._student_id, self._work_id)
        if existing and existing["id"] != self.record_id:
            messagebox.showerror(
                "Ошибка",
                "Сдача этой работы этим студентом уже существует")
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