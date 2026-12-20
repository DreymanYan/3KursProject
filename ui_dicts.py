"""Справочники: группы, учебные работы, студенты."""
import tkinter as tk
from tkinter import ttk, messagebox

from repos import (
    GroupListRepo, GroupRepo, DiscRepo, WorkRepo, StudentRepo,
    group_label, ValidationError,
)
from constants import (
    ALL, GRADE_TYPE_NUMERIC, GRADE_TYPE_PASSFAIL, GRADE_TYPE_LABELS,
)
from ui_utils import open_modal


# ==================== ГРУППЫ ====================
class GroupEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Справочник групп")
        self.geometry("1080x700")
        self._current_group_list_id = None
        self._current_subgroup_id = None
        self._build()
        self._refresh_groups()

    def _build(self):
        flt = ttk.Frame(self, padding=(10, 10, 10, 0))
        flt.pack(fill=tk.X)
        ttk.Label(flt, text="Год поступления:").pack(side=tk.LEFT)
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

        tools = ttk.Frame(self, padding=(10, 6, 10, 0))
        tools.pack(fill=tk.X)
        ttk.Button(tools, text="Добавить группу",
                   command=self._add_group).pack(side=tk.LEFT)
        self.edit_btn = ttk.Button(
            tools, text="Редактировать", command=self._edit_group,
            state="disabled")
        self.edit_btn.pack(side=tk.LEFT, padx=5)

        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        left = ttk.Frame(main)
        main.add(left, weight=2)
        tree_wrap = ttk.Frame(left)
        tree_wrap.pack(fill=tk.BOTH, expand=True)
        self.group_tree = ttk.Treeview(
            tree_wrap, columns=("name", "year", "full"),
            show="headings", selectmode="browse")
        self.group_tree.heading("name", text="Группа")
        self.group_tree.heading("year", text="Год поступления")
        self.group_tree.heading("full", text="Очное")
        self.group_tree.column("name", width=200)
        self.group_tree.column("year", width=120, anchor="center")
        self.group_tree.column("full", width=70, anchor="center")
        self.group_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL,
                            command=self.group_tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.group_tree.configure(yscrollcommand=sb.set)
        self.group_tree.bind("<<TreeviewSelect>>", self._on_group_select)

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

        self.sub_tree = ttk.Treeview(
            sub_frame, columns=("num", "students"),
            show="headings", height=6, selectmode="browse")
        self.sub_tree.heading("num", text="№ подгруппы")
        self.sub_tree.heading("students", text="Студентов")
        self.sub_tree.column("num", width=150, anchor="center")
        self.sub_tree.column("students", width=130, anchor="center")
        self.sub_tree.pack(fill=tk.BOTH, expand=False)
        self.sub_tree.bind("<<TreeviewSelect>>", self._on_subgroup_select)

        stud_frame = ttk.LabelFrame(right, text="Студенты", padding=6)
        stud_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.stud_tree = ttk.Treeview(
            stud_frame, columns=("fio", "budget"), show="headings")
        self.stud_tree.heading("fio", text="ФИО")
        self.stud_tree.heading("budget", text="Бюджет")
        self.stud_tree.column("fio", width=280)
        self.stud_tree.column("budget", width=80, anchor="center")
        self.stud_tree.pack(fill=tk.BOTH, expand=True)

    def _refresh_years(self):
        years = sorted({gl["startYear"] for gl in GroupListRepo.all()},
                       reverse=True)
        self.year_cb["values"] = [ALL] + [str(y) for y in years]
        if not self.year_cb.get():
            self.year_cb.current(0)

    def _refresh_groups(self):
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
        self.edit_btn.configure(state="disabled")
        self._on_group_select()

    def _sync_split_state(self):
        if self._current_group_list_id is None:
            self.split_var.set(False)
            self.split_chk.configure(state="disabled")
            self.add_sub_btn.configure(state="disabled")
            return
        is_split = GroupRepo.is_split(self._current_group_list_id)
        self.split_var.set(is_split)
        self.split_chk.configure(state="normal")
        self.add_sub_btn.configure(
            state="normal" if is_split else "disabled")

    def _on_group_select(self, _e=None):
        sel = self.group_tree.selection()
        if not sel:
            self._current_group_list_id = None
            self.edit_btn.configure(state="disabled")
            self.del_sub_btn.configure(state="disabled")
            self._clear_sub_tree()
            self._clear_stud_tree()
            self._sync_split_state()
            return
        self._current_group_list_id = int(sel[0])
        self.edit_btn.configure(state="normal")
        self._sync_split_state()
        self._refresh_subgroups()

    def _refresh_subgroups(self):
        for iid in self.sub_tree.get_children():
            self.sub_tree.delete(iid)
        if self._current_group_list_id is None:
            return
        is_split = GroupRepo.is_split(self._current_group_list_id)
        for s in GroupRepo.by_group_list(self._current_group_list_id):
            cnt = len(StudentRepo.by_subgroup(s["id"]))
            if s["subgroupNumber"] == 0:
                if is_split and cnt == 0:
                    continue
                label = "(без подгруппы)" if is_split else "(без подгрупп)"
            else:
                label = f"Подгруппа {s['subgroupNumber']}"
            self.sub_tree.insert("", tk.END, iid=s["id"],
                                  values=(label, cnt))

    def _on_split_toggle(self):
        if self._current_group_list_id is None:
            return
        try:
            if self.split_var.get():
                GroupRepo.enable_split(self._current_group_list_id)
            else:
                GroupRepo.disable_split(self._current_group_list_id)
        except ValidationError as exc:
            messagebox.showerror("Ошибка", str(exc))
            self.split_var.set(not self.split_var.get())
            return
        self._sync_split_state()
        self._refresh_subgroups()
        self._refresh_students()

    def _add_subgroup(self):
        if self._current_group_list_id is None:
            return
        subs = GroupRepo.by_group_list(self._current_group_list_id)
        new_num = max((s["subgroupNumber"] for s in subs), default=0) + 1
        if not messagebox.askyesno(
                "Подтверждение",
                f"Добавить подгруппу с номером {new_num}?"):
            return
        try:
            GroupRepo.add_subgroup(self._current_group_list_id)
        except ValidationError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        self._sync_split_state()
        self._refresh_subgroups()

    def _delete_subgroup(self):
        if self._current_subgroup_id is None:
            return
        sub = GroupRepo.get(self._current_subgroup_id)
        if not sub:
            return
        if sub["subgroupNumber"] == 1:
            msg = ("Подгруппа 1 будет преобразована в базовую "
                   "(без подгрупп). Студенты останутся в группе.")
        else:
            msg = ("Студенты будут перемещены в другую подгруппу, "
                   "запись подгруппы удалена.")
        if not messagebox.askyesno("Подтверждение", msg):
            return
        GroupRepo.delete_subgroup(self._current_subgroup_id)
        self._current_subgroup_id = None
        self.del_sub_btn.configure(state="disabled")
        for iid in self.sub_tree.selection():
            self.sub_tree.selection_remove(iid)
        self._clear_stud_tree()
        self._sync_split_state()
        self._refresh_subgroups()

    def _on_subgroup_select(self, _e=None):
        sel = self.sub_tree.selection()
        self._current_subgroup_id = int(sel[0]) if sel else None
        self.del_sub_btn.configure(
            state="normal" if self._current_subgroup_id else "disabled")
        self._refresh_students()

    def _refresh_students(self):
        for iid in self.stud_tree.get_children():
            self.stud_tree.delete(iid)
        if self._current_subgroup_id is None:
            return
        for s in StudentRepo.by_subgroup(self._current_subgroup_id):
            fio = f"{s['family']} {s['name']} {s['sename'] or ''}".strip()
            self.stud_tree.insert(
                "", tk.END, iid=s["id"],
                values=(fio, "Да" if s["budgetForm"] else "Нет"))

    def _clear_sub_tree(self):
        for iid in self.sub_tree.get_children():
            self.sub_tree.delete(iid)

    def _clear_stud_tree(self):
        for iid in self.stud_tree.get_children():
            self.stud_tree.delete(iid)

    def _add_group(self):
        dlg = GroupDialog(self, on_saved=self._refresh_groups)
        open_modal(self, dlg)

    def _edit_group(self):
        if self._current_group_list_id is None:
            return
        dlg = GroupDialog(self, group_id=self._current_group_list_id,
                           on_saved=self._refresh_groups)
        open_modal(self, dlg)


class GroupDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, group_id=None):
        super().__init__(master)
        self.on_saved = on_saved
        self.group_id = group_id
        self._initial_name = ""
        if group_id:
            g = GroupListRepo.get(group_id)
            if g:
                self._initial_name = g["groupName"]
        if group_id:
            self.title(f"Изменить группу: {self._initial_name}")
        else:
            self.title("Добавить новую группу")
        self.geometry("420x310")
        self._build()
        if group_id:
            self._load()

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        header_text = ("Изменить группу: " + self._initial_name
                       if self.group_id else "Добавить новую группу")
        ttk.Label(outer, text=header_text,
                  font=("TkDefaultFont", 11, "bold")).pack(
            anchor="w", pady=(0, 10))

        f = ttk.Frame(outer)
        f.pack(fill=tk.BOTH, expand=True)
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="Наименование:").grid(
            row=0, column=0, sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=30)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Год поступления:").grid(
            row=1, column=0, sticky="w", pady=4)
        self.year_e = ttk.Spinbox(f, from_=2000, to=2100, width=10)
        self.year_e.set(2024)
        self.year_e.grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(f, text="Очное:").grid(row=2, column=0,
                                          sticky="w", pady=4)
        self.full_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, variable=self.full_var).grid(
            row=2, column=1, sticky="w", pady=4)

        ttk.Label(f, text="Комментарий:").grid(
            row=3, column=0, sticky="w", pady=4)
        self.note_e = ttk.Entry(f, width=30)
        self.note_e.grid(row=3, column=1, sticky="ew", pady=4)

        btns = ttk.Frame(outer)
        btns.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Отмена",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)

    def _load(self):
        g = GroupListRepo.get(self.group_id)
        if not g:
            return
        self.name_e.insert(0, g["groupName"])
        self.year_e.set(g["startYear"])
        self.full_var.set(bool(g["isFull"]))
        if g["note"]:
            self.note_e.insert(0, g["note"])

    def _save(self):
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
        except ValidationError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ==================== ДИСЦИПЛИНЫ + РАБОТЫ ====================
class DiscWorkEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Справочник учебных работ")
        self.geometry("1020x660")
        self._current_disc_id = None
        self._current_work_id = None
        self._build()
        self._refresh_discs()

    def _build(self):
        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        left = ttk.Frame(main)
        main.add(left, weight=2)

        tools_d = ttk.Frame(left)
        tools_d.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(tools_d, text="Добавить дисциплину",
                   command=self._add_disc).pack(side=tk.LEFT)
        self.edit_disc_btn = ttk.Button(
            tools_d, text="Редактировать", command=self._edit_disc,
            state="disabled")
        self.edit_disc_btn.pack(side=tk.LEFT, padx=5)

        d_wrap = ttk.Frame(left)
        d_wrap.pack(fill=tk.BOTH, expand=True)
        self.disc_tree = ttk.Treeview(
            d_wrap, columns=("name", "stage", "gradeType"),
            show="headings", selectmode="browse")
        self.disc_tree.heading("name", text="Дисциплина")
        self.disc_tree.heading("stage", text="Курс")
        self.disc_tree.heading("gradeType", text="Шкала")
        self.disc_tree.column("name", width=200)
        self.disc_tree.column("stage", width=50, anchor="center")
        self.disc_tree.column("gradeType", width=110, anchor="center")
        self.disc_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(d_wrap, orient=tk.VERTICAL,
                            command=self.disc_tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.disc_tree.configure(yscrollcommand=sb.set)
        self.disc_tree.bind("<<TreeviewSelect>>", self._on_disc_select)

        right = ttk.LabelFrame(main, text="Работы по дисциплине", padding=6)
        main.add(right, weight=3)

        tools_w = ttk.Frame(right)
        tools_w.pack(fill=tk.X, pady=(0, 4))
        self.add_work_btn = ttk.Button(
            tools_w, text="Добавить работу",
            command=self._add_work, state="disabled")
        self.add_work_btn.pack(side=tk.LEFT)
        self.edit_work_btn = ttk.Button(
            tools_w, text="Редактировать", command=self._edit_work,
            state="disabled")
        self.edit_work_btn.pack(side=tk.LEFT, padx=5)

        w_wrap = ttk.Frame(right)
        w_wrap.pack(fill=tk.BOTH, expand=True)
        self.work_tree = ttk.Treeview(
            w_wrap, columns=("name", "desc", "note"),
            show="headings", selectmode="browse")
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
        self.work_tree.bind("<<TreeviewSelect>>", self._on_work_select)

    def _refresh_discs(self):
        for iid in self.disc_tree.get_children():
            self.disc_tree.delete(iid)
        for d in DiscRepo.all(order_by="discName"):
            scale = GRADE_TYPE_LABELS.get(d["gradeType"], d["gradeType"])
            self.disc_tree.insert("", tk.END, iid=d["id"],
                                    values=(d["discName"], d["stageYear"],
                                            scale))
        self._current_disc_id = None
        self.edit_disc_btn.configure(state="disabled")
        self._on_disc_select()

    def _on_disc_select(self, _e=None):
        sel = self.disc_tree.selection()
        self._current_disc_id = int(sel[0]) if sel else None
        has = self._current_disc_id is not None
        self.edit_disc_btn.configure(state="normal" if has else "disabled")
        self.add_work_btn.configure(state="normal" if has else "disabled")
        self._refresh_works()

    def _refresh_works(self):
        for iid in self.work_tree.get_children():
            self.work_tree.delete(iid)
        self._current_work_id = None
        self.edit_work_btn.configure(state="disabled")
        if self._current_disc_id is None:
            return
        for w in WorkRepo.by_disc(self._current_disc_id):
            self.work_tree.insert(
                "", tk.END, iid=w["id"],
                values=(w["workName"], w["workDescription"] or "",
                        w["note"] or ""))

    def _on_work_select(self, _e=None):
        sel = self.work_tree.selection()
        self._current_work_id = int(sel[0]) if sel else None
        self.edit_work_btn.configure(
            state="normal" if self._current_work_id else "disabled")

    def _add_disc(self):
        dlg = DiscDialog(self, on_saved=self._refresh_discs)
        open_modal(self, dlg)

    def _edit_disc(self):
        if self._current_disc_id is None:
            return
        dlg = DiscDialog(self, disc_id=self._current_disc_id,
                          on_saved=self._refresh_discs)
        open_modal(self, dlg)

    def _add_work(self):
        if self._current_disc_id is None:
            return
        dlg = WorkDialog(self, self._current_disc_id,
                          on_saved=self._refresh_works)
        open_modal(self, dlg)

    def _edit_work(self):
        if self._current_work_id is None or self._current_disc_id is None:
            return
        dlg = WorkDialog(self, self._current_disc_id,
                          work_id=self._current_work_id,
                          on_saved=self._refresh_works)
        open_modal(self, dlg)


class DiscDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, disc_id=None):
        super().__init__(master)
        self.on_saved = on_saved
        self.disc_id = disc_id
        self._initial_name = ""
        if disc_id:
            d = DiscRepo.get(disc_id)
            if d:
                self._initial_name = d["discName"]
        if disc_id:
            self.title(f"Изменить дисциплину: {self._initial_name}")
        else:
            self.title("Добавить новую дисциплину")
        self.geometry("420x290")
        self._build()
        if disc_id:
            self._load()

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        header_text = ("Изменить дисциплину: " + self._initial_name
                       if self.disc_id else "Добавить новую дисциплину")
        ttk.Label(outer, text=header_text,
                  font=("TkDefaultFont", 11, "bold")).pack(
            anchor="w", pady=(0, 10))

        f = ttk.Frame(outer)
        f.pack(fill=tk.BOTH, expand=True)
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="Наименование:").grid(
            row=0, column=0, sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=30)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Курс (1-6):").grid(
            row=1, column=0, sticky="w", pady=4)
        self.stage_e = ttk.Spinbox(f, from_=1, to=6, width=5)
        self.stage_e.set(1)
        self.stage_e.grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(f, text="Шкала оценок:").grid(
            row=2, column=0, sticky="w", pady=4)
        self.gradetype_cb = ttk.Combobox(
            f, state="readonly", width=25,
            values=list(GRADE_TYPE_LABELS.values()))
        self.gradetype_cb.set(GRADE_TYPE_LABELS[GRADE_TYPE_NUMERIC])
        self.gradetype_cb.grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(f, text="Комментарий:").grid(
            row=3, column=0, sticky="w", pady=4)
        self.note_e = ttk.Entry(f, width=30)
        self.note_e.grid(row=3, column=1, sticky="ew", pady=4)

        btns = ttk.Frame(outer)
        btns.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Отмена",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)

    def _load(self):
        d = DiscRepo.get(self.disc_id)
        if not d:
            return
        self.name_e.insert(0, d["discName"])
        self.stage_e.set(d["stageYear"])
        gt = d.get("gradeType") or GRADE_TYPE_NUMERIC
        self.gradetype_cb.set(
            GRADE_TYPE_LABELS.get(gt, GRADE_TYPE_LABELS[GRADE_TYPE_NUMERIC]))
        if d["note"]:
            self.note_e.insert(0, d["note"])

    def _grade_type_from_label(self, label):
        for code, lbl in GRADE_TYPE_LABELS.items():
            if lbl == label:
                return code
        return GRADE_TYPE_NUMERIC

    def _save(self):
        name = self.name_e.get().strip()
        if not name:
            messagebox.showwarning("Внимание", "Укажите название")
            return
        try:
            stage = int(self.stage_e.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Курс должен быть числом")
            return
        grade_type = self._grade_type_from_label(self.gradetype_cb.get())
        try:
            if self.disc_id:
                DiscRepo.update(self.disc_id, name, stage,
                                 self.note_e.get().strip(), grade_type)
            else:
                DiscRepo.create(name, stage, self.note_e.get().strip(),
                                 grade_type)
        except ValidationError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class WorkDialog(tk.Toplevel):
    def __init__(self, master, disc_id, on_saved=None, work_id=None):
        super().__init__(master)
        self.disc_id = disc_id
        self.work_id = work_id
        self.on_saved = on_saved

        disc = DiscRepo.get(disc_id)
        self._disc_name = disc["discName"] if disc else ""
        self._initial_work_name = ""
        if work_id:
            w = WorkRepo.get(work_id)
            if w:
                self._initial_work_name = w["workName"]

        if work_id:
            title = (f"Редактировать работу: {self._initial_work_name} "
                     f"к дисциплине: {self._disc_name}")
        else:
            title = f"Добавить новую работу к дисциплине: {self._disc_name}"
        self.title(title)
        self.geometry("480x310")
        self._build()
        if work_id:
            self._load()

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        header_text = (
            f"Редактировать работу: {self._initial_work_name} "
            f"к дисциплине: {self._disc_name}"
            if self.work_id
            else f"Добавить новую работу к дисциплине: {self._disc_name}"
        )
        ttk.Label(outer, text=header_text,
                  font=("TkDefaultFont", 11, "bold"),
                  wraplength=440, justify="left").pack(
            anchor="w", pady=(0, 10))

        f = ttk.Frame(outer)
        f.pack(fill=tk.BOTH, expand=True)
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="Название:").grid(
            row=0, column=0, sticky="w", pady=4)
        self.name_e = ttk.Entry(f, width=32)
        self.name_e.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Описание:").grid(
            row=1, column=0, sticky="nw", pady=4)
        self.desc_e = tk.Text(f, width=32, height=4)
        self.desc_e.grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Комментарий:").grid(
            row=2, column=0, sticky="w", pady=4)
        self.note_e = ttk.Entry(f, width=32)
        self.note_e.grid(row=2, column=1, sticky="ew", pady=4)

        btns = ttk.Frame(outer)
        btns.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Отмена",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)

    def _load(self):
        w = WorkRepo.get(self.work_id)
        if not w:
            return
        self.name_e.insert(0, w["workName"])
        if w["workDescription"]:
            self.desc_e.insert("1.0", w["workDescription"])
        if w["note"]:
            self.note_e.insert(0, w["note"])

    def _save(self):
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
        except ValidationError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ==================== СТУДЕНТЫ ====================
class StudentEditorWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Список студентов")
        self.geometry("1150x720")
        self._group_lists_filtered = []
        self._subgroups_filtered = []
        self._build()
        self._refresh_all()

    def _build(self):
        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill=tk.X)
        ttk.Button(top, text="Добавить студента",
                   command=self._add).pack(side=tk.LEFT)
        ttk.Button(top, text="Редактировать",
                   command=self._edit).pack(side=tk.LEFT, padx=5)

        filters = ttk.LabelFrame(self, text="Фильтры", padding=10)
        filters.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(filters, text="Год поступления:").grid(
            row=0, column=0, sticky="w")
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
        self.f_sub = ttk.Combobox(filters, state="readonly", width=20)
        self.f_sub.grid(row=1, column=4, columnspan=2, sticky="w",
                          pady=(5, 0))
        self.f_sub.bind("<<ComboboxSelected>>",
                          lambda e: self._on_filter_change("sub"))

        wrap = ttk.Frame(self, padding=(10, 0, 10, 10))
        wrap.pack(fill=tk.BOTH, expand=True)
        self.tree = ttk.Treeview(
            wrap, columns=("fio", "group", "form", "budget"),
            show="headings")
        self.tree.heading("fio", text="ФИО")
        self.tree.heading("group", text="Группа")
        self.tree.heading("form", text="Форма")
        self.tree.heading("budget", text="Бюджет")
        self.tree.column("fio", width=320)
        self.tree.column("group", width=170, anchor="center")
        self.tree.column("form", width=100, anchor="center")
        self.tree.column("budget", width=100, anchor="center")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(wrap, orient=tk.VERTICAL,
                            command=self.tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)

    def _get_year(self):
        v = self.f_year.get()
        return None if not v or v == ALL else int(v)

    def _get_full(self):
        return {"Очно": True, "Заочно": False}.get(self.f_full.get())

    def _get_budget(self):
        return {"Да": True, "Нет": False}.get(self.f_budget.get())

    def _get_group_list_id(self):
        v = self.f_group.get()
        if not v or v == ALL:
            return None
        for gl in self._group_lists_filtered:
            if gl["groupName"] == v:
                return gl["id"]
        return None

    def _get_selected_subgroup(self):
        v = self.f_sub.get()
        if not v or v == ALL:
            return None
        for s in self._subgroups_filtered:
            if s["subgroupNumber"] > 0:
                expected = f"Подгруппа {s['subgroupNumber']}"
            else:
                expected = "(без подгруппы)"
            if expected == v:
                return s
        return None

    def _refresh_all(self):
        years = sorted({gl["startYear"]
                        for gl in GroupListRepo.all()}, reverse=True)
        self.f_year["values"] = [ALL] + [str(y) for y in years]
        if not self.f_year.get():
            self.f_year.current(0)
        self._refresh_group_options()
        self._refresh_subgroup_options()
        self._refresh_list()

    def _on_filter_change(self, kind):
        if kind in ("year", "full"):
            self._refresh_group_options()
            self._refresh_subgroup_options()
        elif kind == "group":
            self._refresh_subgroup_options()
        self._refresh_list()

    def _refresh_group_options(self):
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

    def _refresh_subgroup_options(self):
        gl_id = self._get_group_list_id()
        if gl_id is None:
            self._subgroups_filtered = []
            self.f_sub["values"] = [ALL]
            self.f_sub.set(ALL)
            return
        subs = GroupRepo.by_group_list(gl_id)
        proper = [s for s in subs if s["subgroupNumber"] > 0]
        if proper:
            self._subgroups_filtered = proper
            labels = [ALL] + [
                f"Подгруппа {s['subgroupNumber']}" for s in proper
            ]
        else:
            base = next((s for s in subs
                         if s["subgroupNumber"] == 0), None)
            self._subgroups_filtered = [base] if base else []
            labels = [ALL] + (["(без подгруппы)"] if base else [])
        self.f_sub["values"] = labels
        if self.f_sub.get() not in labels:
            self.f_sub.set(ALL)

    def _refresh_list(self):
        year = self._get_year()
        full = self._get_full()
        gl_id = self._get_group_list_id()
        sub = self._get_selected_subgroup()
        budget = self._get_budget()
        rows = StudentRepo.all_full()
        if year is not None:
            rows = [r for r in rows if r["startYear"] == year]
        if full is not None:
            rows = [r for r in rows if bool(r["isFull"]) == full]
        if gl_id is not None:
            rows = [r for r in rows if r["group_list_id"] == gl_id]
        if sub is not None:
            rows = [r for r in rows if r["subgroup_id"] == sub["id"]]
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

    def _add(self):
        dlg = StudentDialog(
            self, on_saved=self._refresh_list,
            preset_year=self._get_year(),
            preset_full=self._get_full(),
            preset_group_id=self._get_group_list_id())
        open_modal(self, dlg)

    def _edit(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите студента")
            return
        dlg = StudentDialog(
            self, student_id=int(sel[0]), on_saved=self._refresh_list,
            preset_year=self._get_year(),
            preset_full=self._get_full(),
            preset_group_id=self._get_group_list_id())
        open_modal(self, dlg)


class StudentDialog(tk.Toplevel):
    def __init__(self, master, on_saved=None, student_id=None,
                 preset_year=None, preset_full=None, preset_group_id=None):
        super().__init__(master)
        title = ("Редактирование студента" if student_id
                 else "Новый студент")
        self.title(title)
        self.geometry("520x560")
        self.on_saved = on_saved
        self.student_id = student_id
        self._preset_year = preset_year
        self._preset_full = preset_full
        self._preset_group_id = preset_group_id
        self._group_lists = []
        self._subgroups = []
        self._build()
        self._init_filters()
        self._load_student()

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        gf = ttk.LabelFrame(outer, text="Группа и подгруппа", padding=8)
        gf.pack(fill=tk.X, pady=(0, 8))
        gf.columnconfigure(1, weight=1)
        gf.columnconfigure(3, weight=1)

        ttk.Label(gf, text="Год поступления:").grid(
            row=0, column=0, sticky="w")
        self.year_cb = ttk.Combobox(gf, state="readonly", width=10)
        self.year_cb.grid(row=0, column=1, sticky="w", padx=(0, 12))
        self.year_cb.bind("<<ComboboxSelected>>",
                          lambda e: self._on_year_changed())

        ttk.Label(gf, text="Форма:").grid(row=0, column=2, sticky="w")
        self.full_cb = ttk.Combobox(
            gf, state="readonly", width=10, values=["Очно", "Заочно"])
        self.full_cb.grid(row=0, column=3, sticky="w")
        self.full_cb.bind("<<ComboboxSelected>>",
                           lambda e: self._on_form_changed())

        ttk.Label(gf, text="Группа:").grid(row=1, column=0,
                                             sticky="w", pady=(5, 0))
        self.group_cb = ttk.Combobox(gf, state="readonly", width=30)
        self.group_cb.grid(row=1, column=1, columnspan=3, sticky="w",
                            pady=(5, 0))
        self.group_cb.bind("<<ComboboxSelected>>",
                            lambda e: self._on_group_changed())

        ttk.Label(gf, text="Подгруппа:").grid(row=2, column=0,
                                                sticky="w", pady=(5, 0))
        self.sub_cb = ttk.Combobox(gf, state="readonly", width=30)
        self.sub_cb.grid(row=2, column=1, columnspan=3, sticky="w",
                          pady=(5, 0))

        pf = ttk.Frame(outer)
        pf.pack(fill=tk.BOTH, expand=True)
        pf.columnconfigure(1, weight=1)

        for i, (key, label) in enumerate([
            ("family", "Фамилия:"),
            ("name", "Имя:"),
            ("sename", "Отчество:"),
        ]):
            ttk.Label(pf, text=label).grid(row=i, column=0,
                                             sticky="w", pady=3)
            e = ttk.Entry(pf, width=30)
            e.grid(row=i, column=1, sticky="ew", pady=3)
            setattr(self, f"{key}_e", e)

        ttk.Label(pf, text="Бюджет:").grid(row=3, column=0,
                                            sticky="w", pady=3)
        self.budget_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(pf, variable=self.budget_var).grid(
            row=3, column=1, sticky="w", pady=3)

        ttk.Label(pf, text="VK:").grid(row=4, column=0, sticky="w", pady=3)
        self.vk_e = ttk.Entry(pf, width=30)
        self.vk_e.grid(row=4, column=1, sticky="ew", pady=3)

        ttk.Label(pf, text="Git:").grid(row=5, column=0, sticky="w", pady=3)
        self.git_e = ttk.Entry(pf, width=30)
        self.git_e.grid(row=5, column=1, sticky="ew", pady=3)

        ttk.Label(pf, text="Комментарий:").grid(row=6, column=0,
                                                 sticky="w", pady=3)
        self.note_e = ttk.Entry(pf, width=30)
        self.note_e.grid(row=6, column=1, sticky="ew", pady=3)

        btns = ttk.Frame(outer)
        btns.pack(fill=tk.X, pady=(12, 0))
        ttk.Button(btns, text="Сохранить",
                   command=self._save).pack(side=tk.RIGHT, padx=4)
        ttk.Button(btns, text="Отмена",
                   command=self.destroy).pack(side=tk.RIGHT, padx=4)

    def _init_filters(self):
        years = sorted({gl["startYear"]
                        for gl in GroupListRepo.all()}, reverse=True)
        self.year_cb["values"] = [str(y) for y in years]
        if self._preset_year is not None:
            self.year_cb.set(str(self._preset_year))
        elif years:
            self.year_cb.set(str(years[0]))

        if self._preset_full is not None:
            self.full_cb.set("Очно" if self._preset_full else "Заочно")
        else:
            self.full_cb.set("Очно")

        self._refresh_groups()
        if self._preset_group_id is not None:
            for idx, gl in enumerate(self._group_lists):
                if gl["id"] == self._preset_group_id:
                    self.group_cb.current(idx)
                    break
        elif self._group_lists:
            self.group_cb.current(0)
        self._refresh_subgroups()

    def _on_year_changed(self):
        self._refresh_groups()
        if self._group_lists:
            self.group_cb.current(0)
        self._refresh_subgroups()

    def _on_form_changed(self):
        self._refresh_groups()
        if self._group_lists:
            self.group_cb.current(0)
        self._refresh_subgroups()

    def _on_group_changed(self):
        self._refresh_subgroups()

    def _refresh_groups(self):
        try:
            year = (int(self.year_cb.get())
                    if self.year_cb.get() else None)
        except ValueError:
            year = None
        full = {"Очно": True, "Заочно": False}.get(self.full_cb.get())
        group_lists = GroupListRepo.all(order_by="groupName")
        if year is not None:
            group_lists = [gl for gl in group_lists
                            if gl["startYear"] == year]
        if full is not None:
            group_lists = [gl for gl in group_lists
                            if bool(gl["isFull"]) == full]
        self._group_lists = group_lists
        self.group_cb["values"] = [gl["groupName"] for gl in group_lists]

    def _compute_subgroup_options(self, group_list_id, student_id=None):
        """Возвращает (labels, subgroups) — вынесено для читаемости."""
        subs = GroupRepo.by_group_list(group_list_id)
        proper = [s for s in subs if s["subgroupNumber"] > 0]
        if proper:
            labels = [f"Подгруппа {s['subgroupNumber']}" for s in proper]
            subgroups = list(proper)
            # Для редактирования: если студент сидит в базе, добавляем опцию
            if student_id:
                st = StudentRepo.get(student_id)
                if st and st["subgroup_id"]:
                    sub_row = GroupRepo.get(st["subgroup_id"])
                    if sub_row and sub_row["subgroupNumber"] == 0:
                        base = next(
                            (s for s in subs
                             if s["subgroupNumber"] == 0), None)
                        if base:
                            labels.append("(без подгруппы)")
                            subgroups.append(base)
            return labels, subgroups
        base = next((s for s in subs if s["subgroupNumber"] == 0), None)
        if base:
            return ["(без подгруппы)"], [base]
        return [], []

    def _refresh_subgroups(self):
        idx = self.group_cb.current()
        if idx < 0 or idx >= len(self._group_lists):
            self._subgroups = []
            self.sub_cb["values"] = []
            self.sub_cb.set("")
            return
        gl_id = self._group_lists[idx]["id"]
        labels, subgroups = self._compute_subgroup_options(
            gl_id, self.student_id)
        self._subgroups = subgroups
        self.sub_cb["values"] = labels
        if labels:
            self.sub_cb.current(0)

    def _load_student(self):
        if not self.student_id:
            return
        s = StudentRepo.get(self.student_id)
        if not s:
            return
        for key in ("family", "name", "sename"):
            if s[key]:
                getattr(self, f"{key}_e").insert(0, s[key])
        self.budget_var.set(bool(s["budgetForm"]))
        if s["vkLink"]:
            self.vk_e.insert(0, s["vkLink"])
        if s["gitLink"]:
            self.git_e.insert(0, s["gitLink"])
        if s["note"]:
            self.note_e.insert(0, s["note"])

        full_st = StudentRepo.all_full()
        student = next((x for x in full_st if x["id"] == s["id"]), None)
        if not student:
            return
        self.year_cb.set(str(student["startYear"]))
        self.full_cb.set("Очно" if student["isFull"] else "Заочно")
        self._refresh_groups()
        for idx, gl in enumerate(self._group_lists):
            if gl["id"] == student["group_list_id"]:
                self.group_cb.current(idx)
                break
        self._refresh_subgroups()

        if student["subgroupNumber"] > 0:
            target_lbl = f"Подгруппа {student['subgroupNumber']}"
        else:
            target_lbl = "(без подгруппы)"
        try:
            self.sub_cb.current(
                list(self.sub_cb["values"]).index(target_lbl))
        except ValueError:
            pass

    def _save(self):
        family = self.family_e.get().strip()
        name = self.name_e.get().strip()
        if not family or not name:
            messagebox.showwarning("Внимание",
                                     "Фамилия и имя обязательны")
            return
        gi = self.group_cb.current()
        if gi < 0 or gi >= len(self._group_lists):
            messagebox.showwarning("Внимание", "Выберите группу")
            return
        group_id = self._group_lists[gi]["id"]

        sub_idx = self.sub_cb.current()
        subgroup_id = None
        if 0 <= sub_idx < len(self._subgroups):
            subgroup_id = self._subgroups[sub_idx]["id"]

        sename = self.sename_e.get().strip()
        try:
            if self.student_id:
                StudentRepo.update(
                    self.student_id, family, name, group_id, subgroup_id,
                    sename, int(self.budget_var.get()),
                    self.vk_e.get().strip(), self.git_e.get().strip(),
                    self.note_e.get().strip())
            else:
                StudentRepo.create(
                    family, name, group_id, subgroup_id, sename,
                    int(self.budget_var.get()),
                    self.vk_e.get().strip(), self.git_e.get().strip(),
                    self.note_e.get().strip())
        except ValidationError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        except Exception as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()