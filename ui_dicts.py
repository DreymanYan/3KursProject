"""Справочники: группы, учебные работы, студенты."""
import tkinter as tk
from tkinter import ttk, messagebox

from repos import (
    GroupListRepo, GroupRepo, DiscRepo, WorkRepo, StudentRepo, group_label,
)

ALL = "…"


# ==================== Группы ====================
class GroupEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Справочник групп")
        self.geometry("1050x680")
        self._current_group_list_id: int | None = None
        self._current_subgroup_id: int | None = None
        self._build()
        self._refresh_groups()

    def _build(self) -> None:
        flt = ttk.Frame(self, padding=10)
        flt.pack(fill=tk.X)
        ttk.Label(flt, text="Год зачисления:").pack(side=tk.LEFT)
        self.year_cb = ttk.Combobox(flt, state="readonly", width=10)
        self.year_cb.pack(side=tk.LEFT, padx=5)
        self.year_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._refresh_groups())

        ttk.Label(flt, text="Очное:").pack(side=tk.LEFT, padx=(15, 0))
        self.full_cb = ttk.Combobox(flt, state="readonly", width=8,
                                     values=[ALL, "Да", "Нет"])
        self.full_cb.current(0)
        self.full_cb.pack(side=tk.LEFT, padx=5)
        self.full_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._refresh_groups())

        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # --- Левая: список групп + кнопка под ним ---
        left = ttk.Frame(main)
        main.add(left, weight=2)

        tree_wrap = ttk.Frame(left)
        tree_wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("name", "year", "full")
        self.group_tree = ttk.Treeview(
            tree_wrap, columns=cols, show="headings", selectmode="browse")
        self.group_tree.heading("name", text="Группа")
        self.group_tree.heading("year", text="Год")
        self.group_tree.heading("full", text="Очное")
        self.group_tree.column("name", width=200)
        self.group_tree.column("year", width=70, anchor="center")
        self.group_tree.column("full", width=70, anchor="center")
        self.group_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL,
                            command=self.group_tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.group_tree.configure(yscrollcommand=sb.set)
        self.group_tree.bind("<<TreeviewSelect>>", self._on_group_select)

        ttk.Button(left, text="Добавить группу",
                   command=self._add_group).pack(fill=tk.X, pady=(6, 0))

        # --- Правая: подгруппы / студенты ---
        right = ttk.Frame(main)
        main.add(right, weight=3)

        self.split_var = tk.BooleanVar()
        self.split_chk = ttk.Checkbutton(
            right, text="Разделить по подгруппам",
            variable=self.split_var, command=self._on_split_toggle,
            state="disabled")
        self.split_chk.pack(anchor="w", pady=(0, 6))

        sub_frame = ttk.LabelFrame(right, text="Подгруппы", padding=6)
        sub_frame.pack(fill=tk.BOTH, expand=True)

        sub_tools = ttk.Frame(sub_frame)
        sub_tools.pack(fill=tk.X, pady=(0, 4))
        self.add_sub_btn = ttk.Button(
            sub_tools, text="Добавить подгруппу",
            command=self._add_subgroup, state="disabled")
        self.add_sub_btn.pack(side=tk.LEFT)
        self.del_sub_btn = ttk.Button(
            sub_tools, text="Удалить подгруппу",
            command=self._delete_subgroup, state="disabled")
        self.del_sub_btn.pack(side=tk.LEFT, padx=5)

        sub_cols = ("num", "students")
        self.sub_tree = ttk.Treeview(
            sub_frame, columns=sub_cols, show="headings",
            height=6, selectmode="browse")
        self.sub_tree.heading("num", text="№ подгруппы")
        self.sub_tree.heading("students", text="Студентов")
        self.sub_tree.column("num", width=120, anchor="center")
        self.sub_tree.column("students", width=120, anchor="center")
        self.sub_tree.pack(fill=tk.BOTH, expand=False)
        self.sub_tree.bind("<<TreeviewSelect>>", self._on_subgroup_select)

        stud_frame = ttk.LabelFrame(right, text="Студенты",
                                     padding=6)
        stud_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.stud_tree = ttk.Treeview(
            stud_frame, columns=("fio", "budget"), show="headings")
        self.stud_tree.heading("fio", text="ФИО")
        self.stud_tree.heading("budget", text="Бюджет")
        self.stud_tree.column("fio", width=280)
        self.stud_tree.column("budget", width=80, anchor="center")
        self.stud_tree.pack(fill=tk.BOTH, expand=True)

    # --- данные ---
    def _refresh_years(self) -> None:
        years = sorted({gl["startYear"] for gl in GroupListRepo.all()},
                       reverse=True)
        self.year_cb["values"] = [ALL] + [str(y) for y in years]
        if not self.year_cb.get():
            self.year_cb.current(0)

    def _refresh_groups(self) -> None:
        self._refresh_years()
        year = self.year_cb.get()
        full = self.full_cb.get()
        groups = GroupListRepo.all(order_by="groupName")
        if year and year != ALL:
            groups = [g for g in groups if g["startYear"] == int(year)]
        if full == "Да":
            groups = [g for g in groups if g["isFull"]]
        elif full == "Нет":
            groups = [g for g in groups if not g["isFull"]]

        for iid in self.group_tree.get_children():
            self.group_tree.delete(iid)
        for g in groups:
            self.group_tree.insert(
                "", tk.END, iid=g["id"],
                values=(g["groupName"], g["startYear"],
                        "Да" if g["isFull"] else "Нет"))
        self._current_group_list_id = None
        self._on_group_select()

    def _on_group_select(self, _e=None) -> None:
        sel = self.group_tree.selection()
        if not sel:
            self._current_group_list_id = None
            self.split_chk.configure(state="disabled")
            self.split_var.set(False)
            self.add_sub_btn.configure(state="disabled")
            self.del_sub_btn.configure(state="disabled")
            self._clear_sub_tree()
            self._clear_stud_tree()
            return
        self._current_group_list_id = int(sel[0])
        self.split_chk.configure(state="normal")
        is_split = GroupRepo.is_split(self._current_group_list_id)
        self.split_var.set(is_split)
        self.add_sub_btn.configure(
            state="normal" if is_split else "disabled")
        self._refresh_subgroups()

    def _refresh_subgroups(self) -> None:
        for iid in self.sub_tree.get_children():
            self.sub_tree.delete(iid)
        if self._current_group_list_id is None:
            return
        for s in GroupRepo.by_group_list(self._current_group_list_id):
            cnt = len(StudentRepo.by_subgroup(s["id"]))
            label = ("без подгрупп" if s["subgroupNumber"] == 0
                     else f"Подгруппа {s['subgroupNumber']}")
            self.sub_tree.insert("", tk.END, iid=s["id"],
                                  values=(label, cnt))

    def _on_split_toggle(self) -> None:
        if self._current_group_list_id is None:
            return
        try:
            if self.split_var.get():
                GroupRepo.enable_split(self._current_group_list_id)
                self.add_sub_btn.configure(state="normal")
            else:
                GroupRepo.disable_split(self._current_group_list_id)
                self.add_sub_btn.configure(state="disabled")
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            self.split_var.set(not self.split_var.get())
            return
        self._refresh_subgroups()

    def _add_subgroup(self) -> None:
        if self._current_group_list_id is None:
            return
        subs = GroupRepo.by_group_list(self._current_group_list_id)
        new_num = max((s["subgroupNumber"] for s in subs), default=0) + 1
        if not messagebox.askyesno(
                "Подтверждение",
                f"Добавить подгруппу с номером {new_num}?"):
            return
        GroupRepo.add_subgroup(self._current_group_list_id)
        self._refresh_subgroups()

    def _delete_subgroup(self) -> None:
        if self._current_subgroup_id is None:
            return
        sub = GroupRepo.get(self._current_subgroup_id)
        if not sub:
            return
        if sub["subgroupNumber"] == 1:
            msg = ("Подгруппа 1 будет преобразована в базовую "
                   "(без подгрупп). Студенты останутся.")
        else:
            msg = ("Студенты будут перемещены в другую подгруппу, "
                   "запись подгруппы будет удалена.")
        if not messagebox.askyesno("Подтверждение", msg):
            return
        GroupRepo.delete_subgroup(self._current_subgroup_id)
        self._current_subgroup_id = None
        self._refresh_subgroups()
        self._refresh_students()
        self.del_sub_btn.configure(state="disabled")

    def _on_subgroup_select(self, _e=None) -> None:
        sel = self.sub_tree.selection()
        self._current_subgroup_id = int(sel[0]) if sel else None
        self.del_sub_btn.configure(
            state="normal" if self._current_subgroup_id else "disabled")
        self._refresh_students()

    def _refresh_students(self) -> None:
        for iid in self.stud_tree.get_children():
            self.stud_tree.delete(iid)
        if self._current_subgroup_id is None:
            return
        for s in StudentRepo.by_subgroup(self._current_subgroup_id):
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            self.stud_tree.insert(
                "", tk.END, iid=s["id"],
                values=(fio, "Да" if s["budgetForm"] else "Нет"))

    def _clear_sub_tree(self) -> None:
        for iid in self.sub_tree.get_children():
            self.sub_tree.delete(iid)

    def _clear_stud_tree(self) -> None:
        for iid in self.stud_tree.get_children():
            self.stud_tree.delete(iid)

    def _add_group(self) -> None:
        GroupDialog(self, on_saved=self._refresh_groups)


class GroupDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, group_id=None):
        super().__init__(master)
        self.title("Группа")
        self.geometry("400x260")
        self.on_saved = on_saved
        self.group_id = group_id
        self._build()
        if group_id:
            self._load()

    def _build(self) -> None:
        f = ttk.Frame(self, padding=12)
        f.pack(fill=tk.BOTH, expand=True)
        ttk.Label(f, text="Наименование:").grid(row=0, column=0,
                                                 sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=30)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Год зачисления:").grid(row=1, column=0,
                                                    sticky="w", pady=4)
        self.year_e = ttk.Spinbox(f, from_=2000, to=2100, width=10)
        self.year_e.set(2024)
        self.year_e.grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(f, text="Очное:").grid(row=2, column=0, sticky="w", pady=4)
        self.full_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, variable=self.full_var).grid(
            row=2, column=1, sticky="w", pady=4)
        ttk.Label(f, text="Комментарий:").grid(row=3, column=0,
                                                 sticky="w", pady=4)
        self.note_e = ttk.Entry(f, width=30)
        self.note_e.grid(row=3, column=1, sticky="ew", pady=4)
        btns = ttk.Frame(f)
        btns.grid(row=4, column=0, columnspan=2, pady=12)
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(
            side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить", command=self._save).pack(
            side=tk.RIGHT, padx=4)
        f.columnconfigure(1, weight=1)

    def _load(self) -> None:
        g = GroupListRepo.get(self.group_id)
        if not g:
            return
        self.name_e.insert(0, g["groupName"])
        self.year_e.set(g["startYear"])
        self.full_var.set(bool(g["isFull"]))
        if g["note"]:
            self.note_e.insert(0, g["note"])

    def _save(self) -> None:
        name = self.name_e.get().strip()
        if not name:
            messagebox.showwarning("Внимание", "Укажите название")
            return
        try:
            year = int(self.year_e.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Год должен быть числом")
            return
        try:
            if self.group_id:
                GroupListRepo.update(
                    self.group_id, name, year,
                    int(self.full_var.get()), self.note_e.get().strip())
            else:
                GroupListRepo.create(
                    name, year, int(self.full_var.get()),
                    self.note_e.get().strip())
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ==================== Дисциплины + Работы ====================
class DiscWorkEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Справочник учебных работ")
        self.geometry("1000x640")
        self._current_disc_id: int | None = None
        self._build()
        self._refresh_discs()

    def _build(self) -> None:
        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- Левая: дисциплины + кнопка под списком ---
        left = ttk.Frame(main)
        main.add(left, weight=2)
        ttk.Label(left, text="Дисциплины").pack(anchor="w")
        d_wrap = ttk.Frame(left)
        d_wrap.pack(fill=tk.BOTH, expand=True, pady=(2, 0))
        self.disc_tree = ttk.Treeview(
            d_wrap, columns=("name", "stage"), show="headings",
            selectmode="browse")
        self.disc_tree.heading("name", text="Наименование")
        self.disc_tree.heading("stage", text="Курс")
        self.disc_tree.column("name", width=220)
        self.disc_tree.column("stage", width=60, anchor="center")
        self.disc_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(d_wrap, orient=tk.VERTICAL,
                            command=self.disc_tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.disc_tree.configure(yscrollcommand=sb.set)
        self.disc_tree.bind("<<TreeviewSelect>>", self._on_disc_select)

        ttk.Button(left, text="Добавить дисциплину",
                   command=self._add_disc).pack(fill=tk.X, pady=(6, 0))

        # --- Правая: работы ---
        right = ttk.LabelFrame(main, text="Работы по дисциплине",
                                padding=6)
        main.add(right, weight=3)
        tools = ttk.Frame(right)
        tools.pack(fill=tk.X, pady=(0, 4))
        self.add_work_btn = ttk.Button(
            tools, text="Добавить работу",
            command=self._add_work, state="disabled")
        self.add_work_btn.pack(side=tk.LEFT)

        w_wrap = ttk.Frame(right)
        w_wrap.pack(fill=tk.BOTH, expand=True)
        w_cols = ("name", "desc", "note")
        self.work_tree = ttk.Treeview(
            w_wrap, columns=w_cols, show="headings", selectmode="browse")
        self.work_tree.heading("name", text="Работа")
        self.work_tree.heading("desc", text="Описание")
        self.work_tree.heading("note", text="Комментарий")
        self.work_tree.column("name", width=180)
        self.work_tree.column("desc", width=240)
        self.work_tree.column("note", width=150)
        self.work_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb2 = ttk.Scrollbar(w_wrap, orient=tk.VERTICAL,
                             command=self.work_tree.yview)
        sb2.pack(side=tk.RIGHT, fill=tk.Y)
        self.work_tree.configure(yscrollcommand=sb2.set)

    def _refresh_discs(self) -> None:
        for iid in self.disc_tree.get_children():
            self.disc_tree.delete(iid)
        for d in DiscRepo.all(order_by="discName"):
            self.disc_tree.insert("", tk.END, iid=d["id"],
                                    values=(d["discName"], d["stageYear"]))

    def _on_disc_select(self, _e=None) -> None:
        sel = self.disc_tree.selection()
        self._current_disc_id = int(sel[0]) if sel else None
        self.add_work_btn.configure(
            state="normal" if self._current_disc_id else "disabled")
        self._refresh_works()

    def _refresh_works(self) -> None:
        for iid in self.work_tree.get_children():
            self.work_tree.delete(iid)
        if self._current_disc_id is None:
            return
        for w in WorkRepo.by_disc(self._current_disc_id):
            self.work_tree.insert(
                "", tk.END, iid=w["id"],
                values=(w["workName"], w["workDescription"] or "",
                        w["note"] or ""))

    def _add_disc(self) -> None:
        DiscDialog(self, on_saved=self._refresh_discs)

    def _add_work(self) -> None:
        if self._current_disc_id is None:
            return
        WorkDialog(self, self._current_disc_id,
                    on_saved=self._refresh_works)


class DiscDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, disc_id=None):
        super().__init__(master)
        self.title("Дисциплина")
        self.geometry("360x220")
        self.on_saved = on_saved
        self.disc_id = disc_id
        self._build()
        if disc_id:
            self._load()

    def _build(self) -> None:
        f = ttk.Frame(self, padding=12)
        f.pack(fill=tk.BOTH, expand=True)
        ttk.Label(f, text="Наименование:").grid(row=0, column=0,
                                                 sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=30)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Курс (1-6):").grid(row=1, column=0,
                                                sticky="w", pady=4)
        self.stage_e = ttk.Spinbox(f, from_=1, to=6, width=5)
        self.stage_e.set(1)
        self.stage_e.grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(f, text="Комментарий:").grid(row=2, column=0,
                                                 sticky="w", pady=4)
        self.note_e = ttk.Entry(f, width=30)
        self.note_e.grid(row=2, column=1, sticky="ew", pady=4)
        btns = ttk.Frame(f)
        btns.grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(
            side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить", command=self._save).pack(
            side=tk.RIGHT, padx=4)
        f.columnconfigure(1, weight=1)

    def _load(self) -> None:
        d = DiscRepo.get(self.disc_id)
        if not d:
            return
        self.name_e.insert(0, d["discName"])
        self.stage_e.set(d["stageYear"])
        if d["note"]:
            self.note_e.insert(0, d["note"])

    def _save(self) -> None:
        name = self.name_e.get().strip()
        if not name:
            messagebox.showwarning("Внимание", "Укажите название")
            return
        try:
            stage = int(self.stage_e.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Курс должен быть числом")
            return
        try:
            if self.disc_id:
                DiscRepo.update(self.disc_id, name, stage,
                                 self.note_e.get().strip())
            else:
                DiscRepo.create(name, stage, self.note_e.get().strip())
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class WorkDialog(tk.Toplevel):
    def __init__(self, master, disc_id, on_saved=None, work_id=None):
        super().__init__(master)
        self.title("Работа")
        self.geometry("420x260")
        self.disc_id = disc_id
        self.work_id = work_id
        self.on_saved = on_saved
        self._build()
        if work_id:
            self._load()

    def _build(self) -> None:
        f = ttk.Frame(self, padding=12)
        f.pack(fill=tk.BOTH, expand=True)
        ttk.Label(f, text="Название:").grid(row=0, column=0,
                                              sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=32)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Описание:").grid(row=1, column=0,
                                              sticky="nw", pady=4)
        self.desc_e = tk.Text(f, width=32, height=4)
        self.desc_e.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Комментарий:").grid(row=2, column=0,
                                                 sticky="w", pady=4)
        self.note_e = ttk.Entry(f, width=32)
        self.note_e.grid(row=2, column=1, sticky="ew", pady=4)
        btns = ttk.Frame(f)
        btns.grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(
            side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить", command=self._save).pack(
            side=tk.RIGHT, padx=4)
        f.columnconfigure(1, weight=1)

    def _load(self) -> None:
        w = WorkRepo.get(self.work_id)
        if not w:
            return
        self.name_e.insert(0, w["workName"])
        if w["workDescription"]:
            self.desc_e.insert("1.0", w["workDescription"])
        if w["note"]:
            self.note_e.insert(0, w["note"])

    def _save(self) -> None:
        name = self.name_e.get().strip()
        if not name:
            messagebox.showwarning("Внимание", "Укажите название работы")
            return
        desc = self.desc_e.get("1.0", tk.END).strip()
        note = self.note_e.get().strip()
        try:
            if self.work_id:
                WorkRepo.update(self.work_id, self.disc_id,
                                 name, desc, note)
            else:
                WorkRepo.create(self.disc_id, name, desc, note)
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ==================== Студенты ====================
class StudentEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Список студентов")
        self.geometry("1100x700")
        self._build()
        self._refresh_all()

    def _build(self) -> None:
        # Кнопки слева над списком
        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill=tk.X)
        ttk.Button(top, text="Добавить студента",
                   command=self._add).pack(side=tk.LEFT)
        ttk.Button(top, text="Редактировать",
                   command=self._edit).pack(side=tk.LEFT, padx=5)

        # Фильтры
        filters = ttk.LabelFrame(self, text="Фильтры", padding=10)
        filters.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(filters, text="Год:").grid(row=0, column=0, sticky="w")
        self.f_year = ttk.Combobox(filters, state="readonly", width=10)
        self.f_year.grid(row=0, column=1, sticky="w", padx=(0, 12))
        self.f_year.bind("<<ComboboxSelected>>",
                          lambda e: self._on_filter_change("year"))

        ttk.Label(filters, text="Форма:").grid(row=0, column=2, sticky="w")
        self.f_full = ttk.Combobox(filters, state="readonly", width=8,
                                     values=[ALL, "Очно", "Заочно"])
        self.f_full.current(0)
        self.f_full.grid(row=0, column=3, sticky="w", padx=(0, 12))
        self.f_full.bind("<<ComboboxSelected>>",
                           lambda e: self._on_filter_change("full"))

        ttk.Label(filters, text="Бюджет:").grid(row=0, column=4,
                                                  sticky="w")
        self.f_budget = ttk.Combobox(filters, state="readonly", width=8,
                                       values=[ALL, "Да", "Нет"])
        self.f_budget.current(0)
        self.f_budget.grid(row=0, column=5, sticky="w")
        self.f_budget.bind("<<ComboboxSelected>>",
                             lambda e: self._on_filter_change("budget"))

        ttk.Label(filters, text="Группа:").grid(row=1, column=0,
                                                  sticky="w", pady=(5, 0))
        self.f_group = ttk.Combobox(filters, state="readonly", width=22)
        self.f_group.grid(row=1, column=1, columnspan=2, sticky="w",
                            padx=(0, 12), pady=(5, 0))
        self.f_group.bind("<<ComboboxSelected>>",
                            lambda e: self._on_filter_change("group"))

        ttk.Label(filters, text="Подгруппа:").grid(row=1, column=3,
                                                     sticky="w",
                                                     pady=(5, 0))
        self.f_sub = ttk.Combobox(filters, state="readonly", width=18)
        self.f_sub.grid(row=1, column=4, columnspan=2, sticky="w",
                          pady=(5, 0))
        self.f_sub.bind("<<ComboboxSelected>>",
                          lambda e: self._on_filter_change("sub"))

        # Список
        wrap = ttk.Frame(self, padding=(10, 0, 10, 10))
        wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("fio", "group", "form", "budget")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings")
        self.tree.heading("fio", text="ФИО")
        self.tree.heading("group", text="Группа")
        self.tree.heading("form", text="Форма")
        self.tree.heading("budget", text="Бюджет")
        self.tree.column("fio", width=300)
        self.tree.column("group", width=160, anchor="center")
        self.tree.column("form", width=100, anchor="center")
        self.tree.column("budget", width=100, anchor="center")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(wrap, orient=tk.VERTICAL,
                            command=self.tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)

    # --- фильтры ---
    def _get_year(self):
        v = self.f_year.get()
        return None if not v or v == ALL else int(v)

    def _get_full(self):
        v = self.f_full.get()
        return {"Очно": True, "Заочно": False}.get(v)

    def _get_group_list_id(self):
        v = self.f_group.get()
        if not v or v == ALL:
            return None
        for gl in self._group_lists_filtered:
            if gl["groupName"] == v:
                return gl["id"]
        return None

    def _get_subgroup_id(self):
        v = self.f_sub.get()
        if not v or v == ALL:
            return None
        for s in self._subgroups_filtered:
            lbl = ("(без подгрупп)" if s["subgroupNumber"] == 0
                   else f"Подгруппа {s['subgroupNumber']}")
            if lbl == v:
                return s["id"]
        return None

    def _get_budget(self):
        v = self.f_budget.get()
        return {"Да": True, "Нет": False}.get(v)

    def _refresh_all(self) -> None:
        years = sorted({gl["startYear"]
                        for gl in GroupListRepo.all()}, reverse=True)
        self.f_year["values"] = [ALL] + [str(y) for y in years]
        if not self.f_year.get():
            self.f_year.current(0)
        self._refresh_group_options()
        self._refresh_subgroup_options()
        self._refresh_list()

    def _on_filter_change(self, kind: str) -> None:
        if kind in ("year", "full"):
            self._refresh_group_options()
            self._refresh_subgroup_options()
        elif kind == "group":
            self._refresh_subgroup_options()
        self._refresh_list()

    def _refresh_group_options(self) -> None:
        year = self._get_year()
        full = self._get_full()
        group_lists = GroupListRepo.all(order_by="groupName")
        if year is not None:
            group_lists = [gl for gl in group_lists
                            if gl["startYear"] == year]
        if full is not None:
            group_lists = [gl for gl in group_lists
                            if bool(gl["isFull"]) == full]
        self._group_lists_filtered = group_lists
        values = [ALL] + [gl["groupName"] for gl in group_lists]
        self.f_group["values"] = values
        if self.f_group.get() not in values:
            self.f_group.set(ALL)

    def _refresh_subgroup_options(self) -> None:
        gl_id = self._get_group_list_id()
        if gl_id is None:
            self._subgroups_filtered = []
            self.f_sub["values"] = [ALL]
            self.f_sub.set(ALL)
            return
        subs = GroupRepo.by_group_list(gl_id)
        self._subgroups_filtered = subs
        labels = [ALL]
        for s in subs:
            labels.append("(без подгрупп)" if s["subgroupNumber"] == 0
                          else f"Подгруппа {s['subgroupNumber']}")
        self.f_sub["values"] = labels
        if self.f_sub.get() not in labels:
            self.f_sub.set(ALL)

    def _refresh_list(self) -> None:
        year = self._get_year()
        full = self._get_full()
        gl_id = self._get_group_list_id()
        sub_id = self._get_subgroup_id()
        budget = self._get_budget()

        rows = StudentRepo.all_full()
        if year is not None:
            rows = [r for r in rows if r["startYear"] == year]
        if full is not None:
            rows = [r for r in rows if bool(r["isFull"]) == full]
        if gl_id is not None:
            rows = [r for r in rows if r["group_list_id"] == gl_id]
        if sub_id is not None:
            rows = [r for r in rows if r["subgroup_id"] == sub_id]
        if budget is not None:
            rows = [r for r in rows if bool(r["budgetForm"]) == budget]

        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for r in rows:
            fio = f"{r['family']} {r['name']} {r['sename'] or ''}".strip()
            form = "Очно" if r["isFull"] else "Заочно"
            budg = "Да" if r["budgetForm"] else "Нет"
            self.tree.insert(
                "", tk.END, iid=r["id"],
                values=(fio, group_label(r["groupName"],
                                          r["subgroupNumber"]),
                        form, budg))

    def _add(self) -> None:
        StudentDialog(
            self, on_saved=self._refresh_list,
            preset_year=self._get_year(),
            preset_full=self._get_full(),
            preset_group_list_id=self._get_group_list_id())

    def _edit(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите студента")
            return
        StudentDialog(
            self, student_id=int(sel[0]),
            on_saved=self._refresh_list,
            preset_year=self._get_year(),
            preset_full=self._get_full(),
            preset_group_list_id=self._get_group_list_id())


class StudentDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, student_id=None,
                 preset_year=None, preset_full=None,
                 preset_group_list_id=None):
        super().__init__(master)
        self.title("Студент")
        self.geometry("480x400")
        self.on_saved = on_saved
        self.student_id = student_id
        self.preset_year = preset_year
        self.preset_full = preset_full
        self.preset_group_list_id = preset_group_list_id
        self._groups: list = []
        self._build()
        if student_id:
            self._load()

    def _build(self) -> None:
        f = ttk.Frame(self, padding=12)
        f.pack(fill=tk.BOTH, expand=True)
        self.entries = {}
        for i, (key, label) in enumerate([
            ("family", "Фамилия:"),
            ("name", "Имя:"),
            ("sename", "Отчество:"),
        ]):
            ttk.Label(f, text=label).grid(row=i, column=0,
                                            sticky="w", pady=3)
            e = ttk.Entry(f, width=30)
            e.grid(row=i, column=1, sticky="ew", pady=3)
            self.entries[key] = e

        ttk.Label(f, text="Подгруппа:").grid(row=3, column=0,
                                               sticky="w", pady=3)
        self.group_cb = ttk.Combobox(f, state="readonly", width=28)
        self.group_cb.grid(row=3, column=1, sticky="ew", pady=3)
        self._load_groups()

        ttk.Label(f, text="Бюджет:").grid(row=4, column=0,
                                            sticky="w", pady=3)
        self.budget_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, variable=self.budget_var).grid(
            row=4, column=1, sticky="w", pady=3)

        ttk.Label(f, text="VK:").grid(row=5, column=0, sticky="w", pady=3)
        self.vk_e = ttk.Entry(f, width=30)
        self.vk_e.grid(row=5, column=1, sticky="ew", pady=3)

        ttk.Label(f, text="Git:").grid(row=6, column=0, sticky="w", pady=3)
        self.git_e = ttk.Entry(f, width=30)
        self.git_e.grid(row=6, column=1, sticky="ew", pady=3)

        ttk.Label(f, text="Комментарий:").grid(row=7, column=0,
                                                 sticky="w", pady=3)
        self.note_e = ttk.Entry(f, width=30)
        self.note_e.grid(row=7, column=1, sticky="ew", pady=3)

        btns = ttk.Frame(f)
        btns.grid(row=8, column=0, columnspan=2, pady=12)
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(
            side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить", command=self._save).pack(
            side=tk.RIGHT, padx=4)
        f.columnconfigure(1, weight=1)

    def _matches_filter(self, subgroup_row) -> bool:
        if self.preset_year is not None \
                and subgroup_row["startYear"] != self.preset_year:
            return False
        if self.preset_full is not None \
                and bool(subgroup_row["isFull"]) != self.preset_full:
            return False
        if self.preset_group_list_id is not None \
                and subgroup_row["group_id"] != self.preset_group_list_id:
            return False
        return True

    def _load_groups(self) -> None:
        all_subgroups = GroupRepo.all_full()
        filtered = [g for g in all_subgroups if self._matches_filter(g)]
        # В режиме редактирования добавляем текущую подгруппу, если она
        # не попала в фильтр
        if self.student_id:
            st = StudentRepo.get(self.student_id)
            if st:
                current = next(
                    (g for g in all_subgroups
                      if g["id"] == st["group_id"]), None)
                if current and current not in filtered:
                    filtered.insert(0, current)
        self._groups = filtered
        self.group_cb["values"] = [
            group_label(g["groupName"], g["subgroupNumber"])
            for g in filtered
        ]

    def _load(self) -> None:
        s = StudentRepo.get(self.student_id)
        if not s:
            return
        for key in ("family", "name", "sename"):
            if s[key]:
                self.entries[key].insert(0, s[key])
        for idx, g in enumerate(self._groups):
            if g["id"] == s["group_id"]:
                self.group_cb.current(idx)
                break
        self.budget_var.set(bool(s["budgetForm"]))
        if s["vkLink"]:
            self.vk_e.insert(0, s["vkLink"])
        if s["gitLink"]:
            self.git_e.insert(0, s["gitLink"])
        if s["note"]:
            self.note_e.insert(0, s["note"])

    def _save(self) -> None:
        family = self.entries["family"].get().strip()
        name = self.entries["name"].get().strip()
        if not family or not name:
            messagebox.showwarning("Внимание",
                                     "Фамилия и имя обязательны")
            return
        gi = self.group_cb.current()
        if gi < 0:
            messagebox.showwarning("Внимание", "Выберите подгруппу")
            return
        group_id = self._groups[gi]["id"]
        sename = self.entries["sename"].get().strip()
        try:
            if self.student_id:
                StudentRepo.update(
                    self.student_id, family, name, group_id, sename,
                    int(self.budget_var.get()), self.vk_e.get().strip(),
                    self.git_e.get().strip(), self.note_e.get().strip())
            else:
                StudentRepo.create(
                    family, name, group_id, sename,
                    int(self.budget_var.get()), self.vk_e.get().strip(),
                    self.git_e.get().strip(), self.note_e.get().strip())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()
