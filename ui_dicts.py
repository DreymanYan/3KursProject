"""Справочники: группы (+подгруппы) и учебные работы."""
import tkinter as tk
from tkinter import ttk, messagebox

from repos import (
    GroupListRepo, GroupRepo, DiscRepo, WorkRepo, StudentRepo,
    group_label,
)


# ================== Справочник групп ==================
class GroupEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Справочник групп")
        self.geometry("1000x680")
        self._current_group_list_id: int | None = None
        self._current_subgroup_id: int | None = None
        self._build()
        self._refresh_groups()

    # ---- построение ----
    def _build(self) -> None:
        # Верхние фильтры
        flt = ttk.Frame(self, padding=10)
        flt.pack(fill=tk.X)
        ttk.Label(flt, text="Год зачисления:").pack(side=tk.LEFT)
        self.year_cb = ttk.Combobox(flt, state="readonly", width=10)
        self.year_cb.pack(side=tk.LEFT, padx=5)
        self.year_cb.bind("<<ComboboxSelected>>",
                          lambda e: self._refresh_groups())

        ttk.Label(flt, text="Очное:").pack(side=tk.LEFT, padx=(15, 0))
        self.full_cb = ttk.Combobox(
            flt, state="readonly", width=8, values=["…", "Да", "Нет"])
        self.full_cb.current(0)
        self.full_cb.pack(side=tk.LEFT, padx=5)
        self.full_cb.bind("<<ComboboxSelected>>",
                          lambda e: self._refresh_groups())

        ttk.Button(flt, text="Добавить группу",
                   command=self._add_group).pack(side=tk.RIGHT)

        # Основной контейнер
        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # --- Левая: группы ---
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

        # --- Правая: подгруппы / студенты ---
        right = ttk.Frame(main)
        main.add(right, weight=3)

        self.split_var = tk.BooleanVar()
        self.split_chk = ttk.Checkbutton(
            right, text="Разделить по подгруппам",
            variable=self.split_var, command=self._on_split_toggle,
            state="disabled",
        )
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
            sub_frame, columns=sub_cols, show="headings", height=6,
            selectmode="browse")
        self.sub_tree.heading("num", text="№ подгруппы")
        self.sub_tree.heading("students", text="Количество студентов")
        self.sub_tree.column("num", width=110, anchor="center")
        self.sub_tree.column("students", width=160, anchor="center")
        self.sub_tree.pack(fill=tk.BOTH, expand=False)
        self.sub_tree.bind("<<TreeviewSelect>>", self._on_subgroup_select)

        stud_frame = ttk.LabelFrame(right, text="Студенты подгруппы",
                                    padding=6)
        stud_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        stud_cols = ("fio", "budget")
        self.stud_tree = ttk.Treeview(
            stud_frame, columns=stud_cols, show="headings")
        self.stud_tree.heading("fio", text="ФИО")
        self.stud_tree.heading("budget", text="Бюджет")
        self.stud_tree.column("fio", width=280)
        self.stud_tree.column("budget", width=80, anchor="center")
        self.stud_tree.pack(fill=tk.BOTH, expand=True)

    # ---- фильтры и наполнение ----
    def _refresh_years(self) -> None:
        years = sorted({gl["startYear"] for gl in GroupListRepo.all()},
                       reverse=True)
        self.year_cb["values"] = ["…"] + [str(y) for y in years]
        if not self.year_cb.get():
            self.year_cb.current(0)

    def _refresh_groups(self) -> None:
        self._refresh_years()
        year = self.year_cb.get()
        full = self.full_cb.get()
        groups = GroupListRepo.all(order_by="groupName")
        if year and year != "…":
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
                        "Да" if g["isFull"] else "Нет"),
            )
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
        subs = GroupRepo.by_group_list(self._current_group_list_id)
        for s in subs:
            cnt = len(StudentRepo.by_subgroup(s["id"]))
            label = "без подгрупп" if s["subgroupNumber"] == 0 \
                else f"Подгруппа {s['subgroupNumber']}"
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
        max_num = max((s["subgroupNumber"] for s in subs), default=0)
        new_num = max_num + 1
        if not messagebox.askyesno(
            "Подтверждение",
            f"Добавить подгруппу с номером {new_num}?",
        ):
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
            msg = ("Студенты будут перемещены в первую подгруппу, "
                   "запись подгруппы будет удалена.")
        if not messagebox.askyesno("Подтверждение", msg):
            return
        GroupRepo.delete_subgroup(self._current_subgroup_id)
        self._current_subgroup_id = None
        self._refresh_subgroups()
        self._refresh_students()

    # ---- студенты ----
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
                values=(fio, "Да" if s["budgetForm"] else "Нет"),
            )

    def _clear_sub_tree(self) -> None:
        for iid in self.sub_tree.get_children():
            self.sub_tree.delete(iid)

    def _clear_stud_tree(self) -> None:
        for iid in self.stud_tree.get_children():
            self.stud_tree.delete(iid)

    # ---- добавление группы ----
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

        ttk.Label(f, text="Наименование:").grid(row=0, column=0, sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=30)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Год зачисления:").grid(row=1, column=0, sticky="w", pady=4)
        self.year_e = ttk.Spinbox(f, from_=2000, to=2100, width=10)
        self.year_e.set(2024)
        self.year_e.grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(f, text="Очное:").grid(row=2, column=0, sticky="w", pady=4)
        self.full_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, variable=self.full_var).grid(
            row=2, column=1, sticky="w", pady=4)

        ttk.Label(f, text="Комментарий:").grid(row=3, column=0, sticky="w", pady=4)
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
            messagebox.showwarning("Внимание", "Укажите название группы")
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
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ================== Справочник учебных работ ==================
class DiscWorkEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Справочник учебных работ")
        self.geometry("1000x640")
        self._current_disc_id: int | None = None
        self._build()
        self._refresh_discs()

    def _build(self) -> None:
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        ttk.Button(top, text="Добавить дисциплину",
                   command=self._add_disc).pack(side=tk.RIGHT)

        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # --- Левая: дисциплины ---
        left = ttk.Frame(main)
        main.add(left, weight=2)
        ttk.Label(left, text="Дисциплины").pack(anchor="w")
        d_wrap = ttk.Frame(left)
        d_wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("name", "stage")
        self.disc_tree = ttk.Treeview(
            d_wrap, columns=cols, show="headings", selectmode="browse")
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

        # --- Правая: работы ---
        right = ttk.LabelFrame(main, text="Работы по дисциплине", padding=6)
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
                        w["note"] or ""),
            )

    def _add_disc(self) -> None:
        DiscDialog(self, on_saved=self._refresh_discs)

    def _add_work(self) -> None:
        if self._current_disc_id is None:
            return
        WorkDialog(self, self._current_disc_id, on_saved=self._refresh_works)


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
        ttk.Label(f, text="Наименование:").grid(row=0, column=0, sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=30)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Курс (1-6):").grid(row=1, column=0, sticky="w", pady=4)
        self.stage_e = ttk.Spinbox(f, from_=1, to=6, width=5)
        self.stage_e.set(1)
        self.stage_e.grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(f, text="Комментарий:").grid(row=2, column=0, sticky="w", pady=4)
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
        ttk.Label(f, text="Название:").grid(row=0, column=0, sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=32)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Описание:").grid(row=1, column=0, sticky="nw", pady=4)
        self.desc_e = tk.Text(f, width=32, height=4)
        self.desc_e.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(f, text="Комментарий:").grid(row=2, column=0, sticky="w", pady=4)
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
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ================== Студенты ==================
class StudentEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Список студентов")
        self.geometry("1000x600")
        self._students = []
        self._build()
        self._refresh()

    def _build(self) -> None:
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)
        ttk.Button(top, text="Добавить студента",
                   command=self._add).pack(side=tk.RIGHT)
        ttk.Button(top, text="Редактировать",
                   command=self._edit).pack(side=tk.RIGHT, padx=5)

        wrap = ttk.Frame(self, padding=(10, 0))
        wrap.pack(fill=tk.BOTH, expand=True)
        cols = ("fio", "group", "budget", "vk", "git")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings")
        for c, t, w in [("fio", "ФИО", 260), ("group", "Группа", 130),
                         ("budget", "Бюджет", 80),
                         ("vk", "VK", 220), ("git", "Git", 220)]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(wrap, orient=tk.VERTICAL,
                           command=self.tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)

    def _refresh(self) -> None:
        self._students = StudentRepo.all_full()
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for s in self._students:
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            self.tree.insert(
                "", tk.END, iid=s["id"],
                values=(fio,
                        group_label(s["groupName"], s["subgroupNumber"]),
                        "Да" if s["budgetForm"] else "Нет",
                        s["vkLink"] or "", s["gitLink"] or ""),
            )

    def _add(self) -> None:
        StudentDialog(self, on_saved=self._refresh)

    def _edit(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        StudentDialog(self, student_id=int(sel[0]),
                      on_saved=self._refresh)


class StudentDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, student_id=None):
        super().__init__(master)
        self.title("Студент")
        self.geometry("460x380")
        self.on_saved = on_saved
        self.student_id = student_id
        self._build()
        if student_id:
            self._load()

    def _build(self) -> None:
        f = ttk.Frame(self, padding=12)
        f.pack(fill=tk.BOTH, expand=True)

        rows = [
            ("family", "Фамилия:"), ("name", "Имя:"),
            ("sename", "Отчество:"),
        ]
        self.entries = {}
        for i, (key, label) in enumerate(rows):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", pady=3)
            e = ttk.Entry(f, width=30)
            e.grid(row=i, column=1, sticky="ew", pady=3)
            self.entries[key] = e

        ttk.Label(f, text="Подгруппа:").grid(row=3, column=0, sticky="w", pady=3)
        self.group_cb = ttk.Combobox(f, state="readonly", width=28)
        self.group_cb.grid(row=3, column=1, sticky="ew", pady=3)
        self._load_groups()

        ttk.Label(f, text="Бюджет:").grid(row=4, column=0, sticky="w", pady=3)
        self.budget_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, variable=self.budget_var).grid(
            row=4, column=1, sticky="w", pady=3)

        ttk.Label(f, text="VK:").grid(row=5, column=0, sticky="w", pady=3)
        self.vk_e = ttk.Entry(f, width=30)
        self.vk_e.grid(row=5, column=1, sticky="ew", pady=3)

        ttk.Label(f, text="Git:").grid(row=6, column=0, sticky="w", pady=3)
        self.git_e = ttk.Entry(f, width=30)
        self.git_e.grid(row=6, column=1, sticky="ew", pady=3)

        ttk.Label(f, text="Комментарий:").grid(row=7, column=0, sticky="w", pady=3)
        self.note_e = ttk.Entry(f, width=30)
        self.note_e.grid(row=7, column=1, sticky="ew", pady=3)

        btns = ttk.Frame(f)
        btns.grid(row=8, column=0, columnspan=2, pady=12)
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(
            side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Сохранить", command=self._save).pack(
            side=tk.RIGHT, padx=4)
        f.columnconfigure(1, weight=1)

    def _load_groups(self) -> None:
        self._groups = GroupRepo.all_full()
        self.group_cb["values"] = [
            group_label(g["groupName"], g["subgroupNumber"])
            for g in self._groups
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
            messagebox.showwarning("Внимание", "Фамилия и имя обязательны")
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
                    self.git_e.get().strip(), self.note_e.get().strip(),
                )
            else:
                StudentRepo.create(
                    family, name, group_id, sename,
                    int(self.budget_var.get()), self.vk_e.get().strip(),
                    self.git_e.get().strip(), self.note_e.get().strip(),
                )
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()