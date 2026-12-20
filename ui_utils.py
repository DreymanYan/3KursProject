"""Вспомогательные UI-компоненты: календарь, модальность, даты."""
import calendar
import tkinter as tk
from datetime import datetime
from tkinter import ttk


def open_modal(parent, window: tk.Toplevel) -> None:
    """Сделать окно модальным по отношению к parent и дождаться закрытия."""
    try:
        window.transient(parent)
        window.update_idletasks()
        window.grab_set()
        window.focus_set()
    except tk.TclError:
        pass
    parent.wait_window(window)
    try:
        if parent.winfo_exists() and isinstance(parent, tk.Toplevel):
            parent.grab_set()
    except tk.TclError:
        pass


def make_date_input(parent, initial: str = "", width: int = 14):
    """Entry + приклеенная кнопка-календарь.

    Возвращает (frame, entry, btn, var). Кнопка и поле визуально
    образуют единый блок.
    """
    var = tk.StringVar(value=initial)
    frame = ttk.Frame(parent)
    entry = ttk.Entry(frame, textvariable=var, width=width)
    entry.pack(side=tk.LEFT)

    def _pick():
        dlg = CalendarDialog(frame, var.get() or None)
        if dlg.result:
            var.set(dlg.result)

    btn = ttk.Button(frame, text="📅", width=3, command=_pick)
    btn.pack(side=tk.LEFT)
    return frame, entry, btn, var


class CalendarDialog(tk.Toplevel):
    MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
              "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]

    def __init__(self, master, initial: str | None = None):
        super().__init__(master)
        self.title("Выбор даты")
        self.resizable(False, False)
        self.result: str | None = None
        self._current = self._parse_initial(initial)
        self._build()
        self.transient(master)
        self.update_idletasks()
        self.grab_set()
        self.wait_window()

    @staticmethod
    def _parse_initial(initial):
        if not initial:
            return datetime.now()
        for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
            try:
                return datetime.strptime(initial, fmt)
            except ValueError:
                continue
        return datetime.now()

    def _build(self) -> None:
        header = ttk.Frame(self, padding=5)
        header.pack(fill=tk.X)
        ttk.Button(header, text="◀", width=3,
                   command=self._prev_month).pack(side=tk.LEFT)
        self._header_lbl = ttk.Label(header, width=18, anchor="center")
        self._header_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(header, text="▶", width=3,
                   command=self._next_month).pack(side=tk.RIGHT)

        wd = ttk.Frame(self, padding=2)
        wd.pack()
        for i, d in enumerate(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]):
            ttk.Label(wd, text=d, width=4, anchor="center").grid(
                row=0, column=i)

        self._days_frame = ttk.Frame(self, padding=2)
        self._days_frame.pack()
        ttk.Button(self, text="Закрыть",
                   command=self.destroy).pack(pady=5)
        self._render()

    def _render(self) -> None:
        for w in self._days_frame.winfo_children():
            w.destroy()
        self._header_lbl.config(
            text=f"{self.MONTHS[self._current.month - 1]} "
                 f"{self._current.year}")
        cal = calendar.Calendar(firstweekday=0)
        weeks = cal.monthdatescalendar(self._current.year,
                                        self._current.month)
        for i, week in enumerate(weeks):
            for j, day in enumerate(week):
                if day.month != self._current.month:
                    ttk.Label(self._days_frame, text="",
                              width=4).grid(row=i, column=j)
                else:
                    ttk.Button(
                        self._days_frame, text=str(day.day), width=4,
                        command=lambda d=day: self._select(d)
                    ).grid(row=i, column=j)

    def _prev_month(self) -> None:
        if self._current.month == 1:
            self._current = self._current.replace(
                year=self._current.year - 1, month=12)
        else:
            self._current = self._current.replace(
                month=self._current.month - 1)
        self._render()

    def _next_month(self) -> None:
        if self._current.month == 12:
            self._current = self._current.replace(
                year=self._current.year + 1, month=1)
        else:
            self._current = self._current.replace(
                month=self._current.month + 1)
        self._render()

    def _select(self, day) -> None:
        self.result = day.strftime("%d.%m.%Y")
        self.destroy()


def parse_date_safe(text: str):
    """Принимает dd.MM.yyyy или YYYY-MM-DD. Возвращает YYYY-MM-DD или None."""
    text = (text or "").strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def fmt_date_ui(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return iso