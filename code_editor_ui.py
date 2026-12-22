#!/data/data/com.termux/files/usr/bin/python
import os, re, subprocess, sys
from pathlib import Path
from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.widgets import Button, Static, TextArea

BLOCKS = {"if", "else", "elif", "for", "while", "def", "class", "try", "except", "finally", "with"}
PAIRS = {"(": ")", '"': '"'}
ARROWS = {
    "up": "up", "down": "down", "left": "left", "right": "right",
    "kp_up": "up", "kp_down": "down", "kp_left": "left", "kp_right": "right",
    "\x1b[A": "up", "\x1b[B": "down", "\x1b[C": "right", "\x1b[D": "left",
    "\x1bOA": "up", "\x1bOB": "down", "\x1bOC": "right", "\x1bOD": "left",
    "ctrl+b": "left", "ctrl+p": "up", "ctrl+n": "down",
    "ctrl+j": "left", "ctrl+l": "right", "ctrl+k": "down", "alt+i": "up",
    "\x1b[1C": "right", "\x1b[1D": "left", "\x1b[1A": "up", "\x1b[1B": "down",
}
TOKENS = re.compile(
    r"(?P<c>#.*$)|(?P<s>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<k>\b(?:if|else|elif|for|while|def|class|return|import|from|as|try|except|finally|with|pass|break|continue|True|False|None|and|or|not|in|is)\b)"
    r"|(?P<b>\b(?:print|len|range|input|str|int|float|bool|list|dict|open)\b)"
    r"|(?P<n>\b\d+(?:\.\d+)?\b)"
)
STYLES = {"c": "#7D7A72 italic", "s": "#8FBC7A", "k": "#D97757 bold", "b": "#7EB6D9", "n": "#E0B26B"}

class PairLever(Static, can_focus=True):
    class Toggled(Message):
        def __init__(self, value: bool) -> None:
            super().__init__()
            self.value = value

    def __init__(self, value: bool = False, **kw) -> None:
        super().__init__(**kw)
        self.value = value

    def on_mount(self) -> None:
        self._draw()

    def _draw(self) -> None:
        self.update(Text.from_markup("[bold #6BBF73][●━━] AAN[/]" if self.value else "[#9E9B93][━━○] UIT[/]"))

    def toggle(self) -> None:
        self.value = not self.value
        self._draw()
        self.post_message(self.Toggled(self.value))

    def on_key(self, e: events.Key) -> None:
        if e.key in ("enter", "space"):
            e.prevent_default(); e.stop()
            self.toggle()

    def on_click(self) -> None:
        self.focus(); self.toggle()

class SmartCodeArea(TextArea):
    def __init__(self, text: str = "", **kw) -> None:
        self.improve_pairs = False
        self._esc = ""
        super().__init__(text, **kw)

    def get_line(self, i: int) -> Text:
        raw = self.document.get_line(i)
        t = Text(raw, style="#ECE9E1")
        for m in TOKENS.finditer(raw):
            if m.lastgroup:
                t.stylize(STYLES[m.lastgroup], m.start(), m.end())
        return t

    def _move(self, d: str) -> None:
        r, c = self.cursor_location
        cur = len(self.document.get_line(r))
        if d == "left":
            target = (r, c - 1) if c > 0 else (r - 1, len(self.document.get_line(r - 1))) if r > 0 else (r, c)
        elif d == "right":
            target = (r, c + 1) if c < cur else (r + 1, 0) if r < self.document.line_count - 1 else (r, c)
        elif d == "up" and r > 0:
            target = (r - 1, min(c, len(self.document.get_line(r - 1))))
        elif d == "down" and r < self.document.line_count - 1:
            target = (r + 1, min(c, len(self.document.get_line(r + 1))))
        else:
            target = (r, c)
        self.move_cursor(target)
        self.app.query_one("#status", Static).update(f"{d}: {(r, c)} -> {self.cursor_location} (len={cur})")

    async def _on_key(self, e: events.Key) -> None:
        ch = e.character or ""
        if self._esc:
            self._esc += ch
            e.prevent_default(); e.stop()
            if self._esc in ARROWS:
                self._move(ARROWS[self._esc]); self._esc = ""
            elif self._esc.endswith(("C", "D", "A", "B")):
                self._move({"C": "right", "D": "left", "A": "up", "B": "down"}[self._esc[-1]])
                self._esc = ""
            elif len(self._esc) >= 6 or not self._esc.startswith(("\x1b[", "\x1bO")):
                self._esc = ""
            return
        if ch == "\x1b":
            self._esc = "\x1b"
            e.prevent_default(); e.stop()
            return
        arrow = ARROWS.get(e.key) or ARROWS.get(ch)
        if arrow:
            e.prevent_default(); e.stop()
            self._move(arrow)
            return
        r, c = self.cursor_location
        line = self.document.get_line(r)
        before, after = line[:c], line[c:]
        stripped = before.strip()
        indent = before[: len(before) - len(before.lstrip(" "))]
        if self.improve_pairs and ch in ('"', ")") and after.startswith(ch):
            e.prevent_default(); e.stop()
            self.cursor_location = (r, c + 1)
            return
        if self.improve_pairs and ch in PAIRS:
            e.prevent_default(); e.stop()
            self.replace(f"{ch}{PAIRS[ch]}", (r, c), (r, c))
            self.cursor_location = (r, c + 1)
            return
        if e.key == "tab":
            e.prevent_default(); e.stop()
            ins, off = ("()", 1) if stripped == "print" and not after.startswith("(") else ("    ", 4)
            self.replace(ins, (r, c), (r, c))
            self.cursor_location = (r, c + off)
            return
        if e.key == "enter":
            if stripped == "print" and not after.strip():
                e.prevent_default(); e.stop()
                self.replace("()", (r, c), (r, c))
                self.cursor_location = (r, c + 1)
                return
            word = re.split(r"[\s(:]", stripped, maxsplit=1)[0]
            if stripped.endswith(":") or (word in BLOCKS and not after.strip()):
                e.prevent_default(); e.stop()
                pfx = "" if stripped.endswith(":") else ":"
                self.replace(f"{pfx}\n{indent}    ", (r, c), (r, c))
                self.cursor_location = (r + 1, len(indent) + 4)
                return
            if indent:
                e.prevent_default(); e.stop()
                self.replace(f"\n{indent}", (r, c), (r, c))
                self.cursor_location = (r + 1, len(indent))
                return
        if len(e.key) > 1 and e.key not in ("enter", "tab", "space", "backspace", "delete"):
            self.app.query_one("#status", Static).update(f"key={e.key!r} ch={ch!r}")
        await super()._on_key(e)

class WarmCodeEditorApp(App):
    CSS = """
    Screen { background: #141413; color: #ECE9E1; padding: 0 1; }
    #brand_row { height: 1; align: left middle; }
    #spinner { width: 3; color: #D97757; text-style: bold; }
    #title { color: #ECE9E1; text-style: bold; width: auto; }
    #status { color: #9E9B93; margin-left: 2; width: 1fr; }
    #menu_btn { min-width: 10; height: 1; border: none; background: #2E2D2A; color: #ECE9E1; padding: 0 1; }
    #options_menu { display: none; layout: horizontal; height: 3; border: round #D97757; background: #1B1B19; padding: 0 2; align: left middle; }
    #options_menu.open { display: block; layout: horizontal; }
    #shortcuts_menu { display: none; height: auto; border: round #D97757; background: #1B1B19; padding: 0 2; color: #ECE9E1; }
    #shortcuts_menu.open { display: block; }
    #opt_label { color: #ECE9E1; width: auto; height: 1; margin-right: 2; }
    #improve_lever { width: 14; height: 1; padding: 0 1; }
    #improve_lever:focus { background: #2E2D2A; }
    #editor { width: 1fr; height: 1fr; border: round #2E2D2A; padding: 0 1; background: #1B1B19; color: #ECE9E1; }
    """
    BINDINGS = [("ctrl+o", "toggle_menu", "Opties"), ("ctrl+f", "toggle_shortcuts", "Shortcuts"), ("ctrl+s", "save_file", "Opslaan"), ("ctrl+r", "run_file", "Run"), ("ctrl+q", "quit", "Stoppen")]

    def __init__(self, fp: Path) -> None:
        super().__init__()
        self.fp = fp

    def compose(self) -> ComposeResult:
        txt = self.fp.read_text(encoding="utf-8") if self.fp.exists() else ""
        with Horizontal(id="brand_row"):
            yield Static("*", id="spinner")
            yield Static(f"Code Editor — {self.fp.name}", id="title")
            yield Static("Klaar (Ctrl+O | Ctrl+S | Ctrl+R | Ctrl+Q)", id="status")
            yield Button("Opties", id="menu_btn")
        with Horizontal(id="options_menu"):
            yield Static('Improve " and (', id="opt_label")
            yield PairLever(value=False, id="improve_lever")
        yield Static(
            "[bold #D97757]Shortcuts[/]\n"
            "Ctrl+O       Optiemenu openen / sluiten\n"
            "Ctrl+F       Dit shortcut-menu openen / sluiten\n"
            "Ctrl+S       Bestand opslaan\n"
            "Ctrl+R       Opslaan en uitvoeren met Python (max 5s)\n"
            "Ctrl+Q       Editor afsluiten\n"
            "Tab          4 spaties (of () achter print)\n"
            "Enter        Auto-indent na if/for/def/else/... (en lever AAN/UIT)\n"
            "Ctrl+J / L   Cursor links / rechts (Ctrl+K omlaag, Alt+I omhoog)",
            id="shortcuts_menu",
        )
        yield SmartCodeArea(txt, id="editor")

    def on_mount(self) -> None:
        self.query_one("#editor", SmartCodeArea).focus()

    def action_toggle_menu(self) -> None:
        m = self.query_one("#options_menu", Horizontal)
        m.toggle_class("open")
        self.query_one("#improve_lever" if m.has_class("open") else "#editor").focus()

    def action_toggle_shortcuts(self) -> None:
        self.query_one("#shortcuts_menu", Static).toggle_class("open")
        self.query_one("#editor", SmartCodeArea).focus()

    def on_button_pressed(self, e: Button.Pressed) -> None:
        if e.button.id == "menu_btn":
            self.action_toggle_menu()

    def on_pair_lever_toggled(self, e: PairLever.Toggled) -> None:
        self.query_one("#editor", SmartCodeArea).improve_pairs = e.value
        self.query_one("#status", Static).update(f'Improve " and (: {"AAN" if e.value else "UIT"}')

    def action_save_file(self) -> None:
        self.fp.write_text(self.query_one("#editor", SmartCodeArea).text, encoding="utf-8")
        self.query_one("#status", Static).update(f"Opgeslagen: {self.fp.name}")

    def action_run_file(self) -> None:
        self.action_save_file()
        res = subprocess.run([sys.executable, str(self.fp)], capture_output=True, text=True, timeout=5)
        lines = (res.stdout or res.stderr).strip().splitlines()
        self.query_one("#status", Static).update(f"Output: {(lines[-1] if lines else 'Geen output')[:60]}")

if __name__ == "__main__":
    if os.environ.get("CED_LAUNCHER") != "1" or len(sys.argv) < 2:
        print("Gebruik: ced <bestand>")
        sys.exit(1)
    WarmCodeEditorApp(Path(sys.argv[1])).run()
