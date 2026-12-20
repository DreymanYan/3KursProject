"""Главное окно — «витрина» управления учебным процессом."""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from database import init_db
from repos import (
    GroupListRepo,
    GroupRepo,
    DiscRepo,
    WorkRepo,
    StudentRepo,
    EduRepo,
)
from ui_dicts import (
    open_group_list_editor,
    open_group_editor,
    open_disc_editor,
    open_work_editor,
    open_student_editor,
)
from ui_reports import open_group_report, open_summary_report


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Учёт успеваемости студентов")
        self.geometry("1200x720")
        init_db()

        self.student_map = {}
        self.work_map = {}
        self.current_edit_id = None

        self._build_menu()
        self._build_layout()
        self._refresh_all()

    # ---------------- Меню ----------------
    def _build_menu(self) -> None:
        menubar = tk.Menu(self)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Обновить", command=self._refresh_all)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.destroy)
        menubar.add_cascade(label="Файл", menu=file_menu)

        self.config(menu=menubar)

    # ---------------- Раскладка ----------------
    def _build_layout(self) -> None:
        left = ttk.Frame(self, padding=10)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right = ttk.Frame(self, padding=10, width=280)
        right.pack(side=tk.RIGHT, fill=tk.Y)
        right.pack_propagate(False)

        # Левая часть — форма ввода/редактирования
        self._build_form(left)

        # Левая часть — таблица записей
        self._build_table(left)

        # Правая — справочники
        dict_frame = ttk.LabelFrame(right, text="Справочники", padding=10)
        dict_frame.pack(fill=tk.X)

        buttons = [
            ("Справочник групп", self._open_group_list),
            ("Подгруппы", self._open_group),
            ("Справочник дисциплин", self._open_disc),
            ("Список студентов", self._open_student),
            ("Список учебных работ", self._open_work),
        ]
        for text, cb in buttons:
            ttk.Button(
                dict_frame, text=text, command=cb, width=27
            ).pack(fill=tk.X, pady=2)

        # Правая — отчёты
        rep_frame = ttk.LabelFrame(right, text="Отчёты", padding=10)
        rep_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(
            rep_frame, text="Ведомость по группе",
            command=self._open_group_report, width=27,
        ).pack(fill=tk.X, pady=2)
        ttk.Button(
            rep_frame, text="Сводный отчёт успеваемости",
            command=self._open_summary_report, width=27,
        ).pack(fill=tk.X, pady=2)

    def _build_form(self, parent) -> None:
        frame = ttk.LabelFrame(
            parent, text="Данные об учебном процессе", padding=10
        )
        frame.pack(fill=tk.X)

        ttk.Label(frame, text="Студент:").grid(
            row=0, column=0, sticky="w", pady=3)
        self.student_var = tk.StringVar()
        self.student_cb = ttk.Combobox(
            frame, textvariable=self.student_var, state="readonly", width=45
        )
        self.student_cb.grid(row=0, column=1, sticky="ew", pady=3)
        self.student_cb.bind(
            "<<ComboboxSelected>>", self._on_student_selected)

        ttk.Label(frame, text="Работа:").grid(
            row=1, column=0, sticky="w", pady=3)
        self.work_var = tk.StringVar()
        self.work_cb = ttk.Combobox(
            frame, textvariable=self.work_var, state="readonly", width=45
        )
        self.work_cb.grid(row=1, column=1, sticky="ew", pady=3)

        ttk.Label(frame, text="Оценка (0-100):").grid(
            row=2, column=0, sticky="w", pady=3)
        self.grade_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.grade_var, width=10).grid(
            row=2, column=1, sticky="w", pady=3)

        ttk.Label(frame, text="Дата сдачи:").grid(
            row=3, column=0, sticky="w", pady=3)
        self.date_var = tk.StringVar(
            value=datetime.now().strftime("%Y-%m-%d"))
        ttk.Entry(frame, textvariable=self.date_var, width=15).grid(
            row=3, column=1, sticky="w", pady=3)

        ttk.Label(frame, text="Заметка:").grid(
            row=4, column=0, sticky="w", pady=3)
        self.note_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.note_var, width=45).grid(
            row=4, column=1, sticky="ew", pady=3)

        btns = ttk.Frame(frame)
        btns.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(btns, text="Сохранить", command=self._save).pack(
            side=tk.LEFT, padx=5)
        ttk.Button(btns, text="Очистить", command=self._clear_form).pack(
            side=tk.LEFT, padx=5)

        frame.columnconfigure(1, weight=1)

    def _build_table(self, parent) -> None:
        frame = ttk.LabelFrame(parent, text="Записи об успеваемости",
                               padding=10)
        frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        tb = ttk.Frame(frame)
        tb.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(tb, text="Удалить выбранную",
                   command=self._delete_selected).pack(side=tk.LEFT)
        ttk.Button(tb, text="Обновить",
                   command=self._refresh_all).pack(side=tk.LEFT, padx=5)

        tree_container = ttk.Frame(frame)
        tree_container.pack(fill=tk.BOTH, expand=True)

        cols = ("id", "student", "work", "grade", "date", "note")
        self.tree = ttk.Treeview(
            tree_container, columns=cols, show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("student", text="Студент")
        self.tree.heading("work", text="Работа")
        self.tree.heading("grade", text="Оценка")
        self.tree.heading("date", text="Дата сдачи")
        self.tree.heading("note", text="Заметка")
        self.tree.column("id", width=45, anchor="center")
        self.tree.column("student", width=220)
        self.tree.column("work", width=220)
        self.tree.column("grade", width=70, anchor="center")
        self.tree.column("date", width=100, anchor="center")
        self.tree.column("note", width=200)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(
            tree_container, orient=tk.VERTICAL, command=self.tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_row_selected)

    # ---------------- Обновление ----------------
    def _refresh_all(self) -> None:
        self._refresh_form_options()
        self._refresh_table()

    def _refresh_form_options(self) -> None:
        students = StudentRepo.all_full()
        self.student_cb["values"] = [
            f'{s["family"]} {s["name"]} {s["sename"] or ""} '
            f'({s["groupName"]}/{s["subgroupNumber"]})'
            for s in students
        ]
        self.student_map = {i: s["id"] for i, s in enumerate(students)}

        works = WorkRepo.all_full()
        self.work_cb["values"] = [
            f'{w["discName"]} / {w["workName"]}' for w in works
        ]
        self.work_map = {i: w["id"] for i, w in enumerate(works)}

    def _refresh_table(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for r in EduRepo.all_full():
            self.tree.insert("", tk.END, iid=r["id"], values=(
                r["id"], r["student_name"], r["work_name"],
                r["grad"] if r["grad"] is not None else "—",
                r["dateGrad"] or "", r["note"] or "",
            ))

    # ---------------- Обработчики ----------------
    def _on_student_selected(self, _event) -> None:
        self.current_edit_id = None

    def _on_row_selected(self, _event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        row = EduRepo.get(int(sel[0]))
        if not row:
            return
        self.current_edit_id = row["id"]

        for i, s_id in self.student_map.items():
            if s_id == row["student_id"]:
                self.student_cb.current(i)
                break
        for i, w_id in self.work_map.items():
            if w_id == row["work_id"]:
                self.work_cb.current(i)
                break

        self.grade_var.set("" if row["grad"] is None else str(row["grad"]))
        self.date_var.set(row["dateGrad"] or "")
        self.note_var.set(row["note"] or "")

    def _clear_form(self) -> None:
        self.current_edit_id = None
        self.student_cb.set("")
        self.work_cb.set("")
        self.grade_var.set("")
        self.date_var.set(datetime.now().strftime("%Y-%m-%d"))
        self.note_var.set("")
        self.tree.selection_remove(*self.tree.selection())

    def _save(self) -> None:
        si = self.student_cb.current()
        wi = self.work_cb.current()
        if si < 0 or wi < 0:
            messagebox.showwarning(
                "Внимание", "Выберите студента и работу")
            return
        student_id = self.student_map[si]
        work_id = self.work_map[wi]

        grad = None
        gtext = self.grade_var.get().strip()
        if gtext:
            try:
                grad = int(gtext)
            except ValueError:
                messagebox.showerror(
                    "Ошибка", "Оценка должна быть целым числом")
                return
            if not 0 <= grad <= 100:
                messagebox.showerror(
                    "Ошибка", "Оценка должна быть в диапазоне 0-100")
                return

        dateGrad = self.date_var.get().strip() or None
        note = self.note_var.get().strip()

        try:
            if self.current_edit_id is not None:
                EduRepo.update(
                    self.current_edit_id, student_id, work_id,
                    grad, dateGrad, note,
                )
            else:
                existing = EduRepo.find(student_id, work_id)
                if existing:
                    EduRepo.update(
                        existing["id"], student_id, work_id,
                        grad, dateGrad, note,
                    )
                else:
                    EduRepo.create(
                        student_id, work_id, grad, dateGrad, note,
                    )
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return

        self._clear_form()
        self._refresh_table()

    def _delete_selected(self) -> None:
        if self.current_edit_id is None:
            messagebox.showwarning("Внимание", "Выберите запись")
            return
        if not messagebox.askyesno("Подтверждение", "Удалить запись?"):
            return
        EduRepo.soft_delete(self.current_edit_id)
        self._clear_form()
        self._refresh_table()

    # ---------------- Открытие справочников / отчётов ----------------
    def _open_dict(self, factory) -> None:
        win = factory(self)
        self.wait_window(win)
        self._refresh_all()

    def _open_group_list(self):
        self._open_dict(open_group_list_editor)

    def _open_group(self):
        self._open_dict(open_group_editor)

    def _open_disc(self):
        self._open_dict(open_disc_editor)

    def _open_student(self):
        self._open_dict(open_student_editor)

    def _open_work(self):
        self._open_dict(open_work_editor)

    def _open_group_report(self):
        open_group_report(self)

    def _open_summary_report(self):
        open_summary_report(self)