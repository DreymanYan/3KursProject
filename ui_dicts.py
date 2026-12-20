"""Универсальный редактор справочников + фабричные функции."""
import tkinter as tk
from tkinter import ttk, messagebox

from repos import (
    GroupListRepo,
    GroupRepo,
    DiscRepo,
    WorkRepo,
    StudentRepo,
)


class DictEditor(tk.Toplevel):
    """Универсальное окно редактирования справочника.

    fields — список словарей с ключами:
        name      : имя колонки БД
        label     : отображаемое имя
        type      : 'text' | 'int' | 'bool' | 'fk'
        required  : bool
        fk_options: callable -> [(value, label), ...]   (для type='fk')
        width     : ширина колонки
    """

    def __init__(self, master, title, repo, fields):
        super().__init__(master)
        self.title(title)
        self.geometry("900x600")
        self.repo = repo
        self.fields = fields
        self.current_edit_id = None
        self._build()
        self._refresh()

    def _build(self) -> None:
        container = ttk.Frame(self, padding=10)
        container.pack(fill=tk.BOTH, expand=True)

        tree_container = ttk.Frame(container)
        tree_container.pack(fill=tk.BOTH, expand=True)

        cols = tuple(f["name"] for f in self.fields)
        self.tree = ttk.Treeview(tree_container, columns=cols, show="headings")
        for f in self.fields:
            self.tree.heading(f["name"], text=f["label"])
            self.tree.column(f["name"], width=f.get("width", 120))
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(
            tree_container, orient=tk.VERTICAL, command=self.tree.yview
        )
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        form = ttk.LabelFrame(container, text="Редактирование", padding=10)
        form.pack(fill=tk.X, pady=(10, 0))

        self.widgets = {}
        for i, f in enumerate(self.fields):
            ttk.Label(form, text=f["label"] + ":").grid(
                row=i, column=0, sticky="w", pady=2
            )
            if f["type"] == "bool":
                var = tk.BooleanVar()
                w = ttk.Checkbutton(form, variable=var)
            elif f["type"] == "fk":
                var = tk.StringVar()
                w = ttk.Combobox(
                    form, textvariable=var, state="readonly", width=40
                )
            else:
                var = tk.StringVar()
                w = ttk.Entry(form, textvariable=var, width=40)
            w.grid(row=i, column=1, sticky="ew", pady=2)
            self.widgets[f["name"]] = (var, w, f)
        form.columnconfigure(1, weight=1)

        btns = ttk.Frame(form)
        btns.grid(row=len(self.fields), column=0, columnspan=2, pady=10)
        ttk.Button(btns, text="Добавить", command=self._create).pack(
            side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Сохранить", command=self._update).pack(
            side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Удалить", command=self._delete).pack(
            side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Очистить", command=self._clear).pack(
            side=tk.LEFT, padx=4)

    def _load_fk_options(self) -> None:
        for f in self.fields:
            if f["type"] == "fk":
                _, w, _ = self.widgets[f["name"]]
                options = f["fk_options"]()
                w["values"] = [label for _, label in options]

    def _refresh(self) -> None:
        self._load_fk_options()
        for iid in self.tree.get_children():
            self.tree.delete(iid)

        for row in self.repo.all():
            values = []
            for f in self.fields:
                v = row.get(f["name"])
                if f["type"] == "bool":
                    v = "Да" if v else "Нет"
                elif f["type"] == "fk":
                    options = f["fk_options"]()
                    v = next(
                        (lbl for val, lbl in options if val == v),
                        str(v),
                    )
                values.append(v)
            self.tree.insert("", tk.END, iid=row["id"], values=values)

    def _on_select(self, _event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        id_ = int(sel[0])
        row = self.repo.get(id_)
        if not row:
            return
        self.current_edit_id = id_
        for f in self.fields:
            var, _, _ = self.widgets[f["name"]]
            v = row.get(f["name"])
            if f["type"] == "bool":
                var.set(bool(v))
            elif f["type"] == "fk":
                options = f["fk_options"]()
                var.set(next((lbl for val, lbl in options if val == v), ""))
            else:
                var.set("" if v is None else str(v))

    def _clear(self) -> None:
        self.current_edit_id = None
        for f in self.fields:
            var, _, _ = self.widgets[f["name"]]
            var.set(False if f["type"] == "bool" else "")
        self.tree.selection_remove(*self.tree.selection())

    def _collect(self):
        data = {}
        for f in self.fields:
            var, _, _ = self.widgets[f["name"]]
            v = var.get()
            if f["type"] == "bool":
                v = 1 if v else 0
            elif f["type"] == "int":
                s = str(v).strip()
                if not s:
                    if f.get("required"):
                        messagebox.showerror(
                            "Ошибка",
                            f'Поле "{f["label"]}" обязательно',
                        )
                        return None
                    v = None
                else:
                    try:
                        v = int(s)
                    except ValueError:
                        messagebox.showerror(
                            "Ошибка",
                            f'Поле "{f["label"]}" должно быть целым',
                        )
                        return None
            elif f["type"] == "fk":
                options = f["fk_options"]()
                match = next((val for val, lbl in options if lbl == v), None)
                if match is None and f.get("required"):
                    messagebox.showerror(
                        "Ошибка",
                        f'Выберите значение для "{f["label"]}"',
                    )
                    return None
                v = match
            else:
                if f.get("required") and not str(v).strip():
                    messagebox.showerror(
                        "Ошибка",
                        f'Поле "{f["label"]}" обязательно',
                    )
                    return None
            data[f["name"]] = v
        return data

    def _create(self) -> None:
        data = self._collect()
        if data is None:
            return
        try:
            self.repo.create(**data)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        self._refresh()
        self._clear()

    def _update(self) -> None:
        if self.current_edit_id is None:
            messagebox.showwarning("Внимание", "Выберите запись")
            return
        data = self._collect()
        if data is None:
            return
        try:
            self.repo.update(self.current_edit_id, **data)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        self._refresh()

    def _delete(self) -> None:
        if self.current_edit_id is None:
            messagebox.showwarning("Внимание", "Выберите запись")
            return
        if not messagebox.askyesno("Подтверждение", "Удалить запись?"):
            return
        try:
            self.repo.soft_delete(self.current_edit_id)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Ошибка", str(exc))
            return
        self._refresh()
        self._clear()


# ---------- Фабричные функции для каждого справочника ----------

def open_group_list_editor(master):
    return DictEditor(master, "Справочник групп", GroupListRepo, [
        {"name": "groupName", "label": "Наименование группы",
         "type": "text", "required": True, "width": 200},
        {"name": "startYear", "label": "Год зачисления",
         "type": "int", "required": True, "width": 120},
        {"name": "isFull", "label": "Очное отделение",
         "type": "bool", "width": 120},
        {"name": "note", "label": "Комментарий",
         "type": "text", "width": 250},
    ])


def open_group_editor(master):
    return DictEditor(master, "Подгруппы", GroupRepo, [
        {"name": "group_id", "label": "Группа", "type": "fk",
         "required": True, "width": 300,
         "fk_options": lambda: [
             (g["id"], g["groupName"]) for g in GroupListRepo.all()
         ]},
        {"name": "subgroupNumber", "label": "Номер подгруппы (1-16)",
         "type": "int", "required": True, "width": 150},
    ])


def open_disc_editor(master):
    return DictEditor(master, "Справочник дисциплин", DiscRepo, [
        {"name": "discName", "label": "Наименование дисциплины",
         "type": "text", "required": True, "width": 250},
        {"name": "stageYear", "label": "Курс (1-6)",
         "type": "int", "required": True, "width": 100},
        {"name": "note", "label": "Комментарий",
         "type": "text", "width": 250},
    ])


def open_work_editor(master):
    return DictEditor(master, "Список учебных работ", WorkRepo, [
        {"name": "disc_id", "label": "Дисциплина", "type": "fk",
         "required": True, "width": 200,
         "fk_options": lambda: [
             (d["id"], d["discName"]) for d in DiscRepo.all()
         ]},
        {"name": "workName", "label": "Название работы",
         "type": "text", "required": True, "width": 200},
        {"name": "workDescription", "label": "Описание",
         "type": "text", "width": 250},
        {"name": "note", "label": "Комментарий",
         "type": "text", "width": 150},
    ])


def open_student_editor(master):
    return DictEditor(master, "Список студентов", StudentRepo, [
        {"name": "family", "label": "Фамилия",
         "type": "text", "required": True, "width": 130},
        {"name": "name", "label": "Имя",
         "type": "text", "required": True, "width": 110},
        {"name": "sename", "label": "Отчество",
         "type": "text", "width": 130},
        {"name": "group_id", "label": "Подгруппа", "type": "fk",
         "required": True, "width": 180,
         "fk_options": lambda: [
             (g["id"], f'{g["groupName"]} / {g["subgroupNumber"]}')
             for g in GroupRepo.all_full()
         ]},
        {"name": "budgetForm", "label": "Бюджет",
         "type": "bool", "width": 80},
        {"name": "vkLink", "label": "VK",
         "type": "text", "width": 160},
        {"name": "gitLink", "label": "Git",
         "type": "text", "width": 160},
        {"name": "note", "label": "Комментарий",
         "type": "text", "width": 150},
    ])