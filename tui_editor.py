#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy",
#   "requests",
#   "textual",
# ]
# ///

import threading

import numpy as np
from rich.segment import Segment
from rich.style import Style
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.geometry import Size
from textual.strip import Strip
from textual.widget import Widget
from textual.widgets import Button, Footer, Header, Static

from clack import HEIGHT, WIDTH, blank_screen, clack_post

ON = b'x'
OFF = b'.'
CELL_WIDTH = 2

ON_STYLE = Style(bgcolor="#f0f0f0")
OFF_STYLE = Style(color="#444444", bgcolor="#000000")
CURSOR_ON_STYLE = Style(color="#d04040", bgcolor="#f0f0f0", bold=True)
CURSOR_OFF_STYLE = Style(color="#ff6060", bgcolor="#000000", bold=True)


class DisplayPoster:
    """Send screens to the clack from a background thread, latest wins."""

    def __init__(self, on_error):
        self.on_error = on_error
        self.pending = None
        self.lock = threading.Lock()
        self.wakeup = threading.Event()
        threading.Thread(target=self.run, daemon=True).start()

    def submit(self, screen_bytes):
        """Queue a screen to be posted, replacing any unsent one."""
        with self.lock:
            self.pending = screen_bytes
        self.wakeup.set()

    def run(self):
        """Post queued screens until the process exits."""
        while True:
            self.wakeup.wait()
            self.wakeup.clear()
            with self.lock:
                screen_bytes, self.pending = self.pending, None
            if screen_bytes is None:
                continue
            try:
                clack_post(screen_bytes)
            except Exception as error:
                self.on_error(error)


class PixelCanvas(Widget):
    """An editable grid of clack pixels drawn with the mouse or keyboard."""

    DEFAULT_CSS = """
    PixelCanvas {
        width: auto;
        height: auto;
        border: round $accent;
    }
    """

    def __init__(self, data, on_change):
        super().__init__()
        self.data = data
        self.on_change = on_change
        self.paint_value = None
        self.cursor = (0, 0)

    @property
    def rows(self):
        return self.data.shape[0]

    @property
    def cols(self):
        return self.data.shape[1]

    def get_content_width(self, container: Size, viewport: Size) -> int:
        return self.cols * CELL_WIDTH

    def get_content_height(self, container: Size, viewport: Size,
                           width: int) -> int:
        return self.rows

    def render_line(self, y: int) -> Strip:
        if y >= self.rows:
            return Strip.blank(self.size.width)
        cursor_x, cursor_y = self.cursor
        segments = []
        for x in range(self.cols):
            is_on = self.data[y, x] == ON
            if (x, y) == (cursor_x, cursor_y) and self.has_focus:
                style = CURSOR_ON_STYLE if is_on else CURSOR_OFF_STYLE
                segments.append(Segment("[]", style))
            elif is_on:
                segments.append(Segment("  ", ON_STYLE))
            else:
                segments.append(Segment(" ·", OFF_STYLE))
        return Strip(segments, self.cols * CELL_WIDTH)

    def set_data(self, data):
        """Replace the pixel data, resizing the widget if needed."""
        self.data = data
        cursor_x, cursor_y = self.cursor
        self.cursor = (min(cursor_x, self.cols - 1),
                       min(cursor_y, self.rows - 1))
        self.refresh(layout=True)
        self.on_change()

    def cell_at(self, event):
        """Return the (x, y) pixel under a mouse event, or None."""
        offset = event.get_content_offset_capture(self)
        x, y = offset.x // CELL_WIDTH, offset.y
        if 0 <= x < self.cols and 0 <= y < self.rows:
            return x, y
        return None

    def paint(self, x, y, value):
        """Set one pixel and publish the change if it differs."""
        if self.data[y, x] != value:
            self.data[y, x] = value
            self.refresh()
            self.on_change()

    def on_mouse_down(self, event) -> None:
        cell = self.cell_at(event)
        if cell is None:
            return
        x, y = cell
        self.cursor = cell
        self.paint_value = OFF if self.data[y, x] == ON else ON
        self.capture_mouse()
        self.paint(x, y, self.paint_value)

    def on_mouse_move(self, event) -> None:
        if self.paint_value is None:
            return
        cell = self.cell_at(event)
        if cell is not None:
            self.paint(*cell, self.paint_value)

    def on_mouse_up(self, event) -> None:
        self.paint_value = None
        self.capture_mouse(False)

    def move_cursor(self, dx, dy):
        """Move the keyboard cursor, wrapping at the edges."""
        cursor_x, cursor_y = self.cursor
        self.cursor = ((cursor_x + dx) % self.cols,
                       (cursor_y + dy) % self.rows)
        self.refresh()

    def toggle_cursor(self):
        """Toggle the pixel under the keyboard cursor."""
        x, y = self.cursor
        self.paint(x, y, OFF if self.data[y, x] == ON else ON)

    def on_focus(self) -> None:
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()


class ClackTuiEditor(App):
    """A terminal pixel editor for the Clack display."""

    TITLE = "Clack Display Editor"

    CSS = """
    Screen {
        align: center middle;
    }
    #main {
        width: auto;
        height: auto;
    }
    #buttons {
        width: 20;
        height: auto;
        margin-left: 2;
    }
    #buttons Button {
        width: 100%;
        margin-bottom: 1;
    }
    #status {
        width: 20;
        margin-left: 2;
        color: $text-muted;
    }
    """

    BINDINGS = [
        Binding("c", "clear", "Clear"),
        Binding("i", "invert", "Invert"),
        Binding("r", "rotate", "Rotate"),
        Binding("h", "flip_horizontal", "Flip H"),
        Binding("v", "flip_vertical", "Flip V"),
        Binding("q", "quit", "Quit"),
        Binding("up", "move(0, -1)", show=False),
        Binding("down", "move(0, 1)", show=False),
        Binding("left", "move(-1, 0)", show=False),
        Binding("right", "move(1, 0)", show=False),
        Binding("space,enter", "toggle", "Toggle", show=False),
    ]

    def __init__(self):
        super().__init__()
        self.poster = DisplayPoster(self.report_post_error)
        self.canvas = PixelCanvas(blank_screen(HEIGHT, WIDTH),
                                  self.post_to_display)
        self.canvas.can_focus = True

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main"):
            yield self.canvas
            with Vertical(id="buttons"):
                yield Button("Clear", id="clear", variant="error")
                yield Button("Invert", id="invert")
                yield Button("Rotate", id="rotate", variant="primary")
                yield Button("Flip Horizontal", id="flip_horizontal")
                yield Button("Flip Vertical", id="flip_vertical")
                yield Static("Click/drag to draw.\nArrows + space to "
                             "toggle.", id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.canvas.focus()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        await self.run_action(event.button.id)
        self.canvas.focus()

    def post_to_display(self):
        """Send the current pixels to the clack, rotated to match it."""
        rotated = np.rot90(self.canvas.data, k=2)
        self.poster.submit(b'\n'.join(b''.join(row) for row in rotated))

    def report_post_error(self, error):
        """Show a posting failure from the background thread."""
        self.call_from_thread(self.notify, f"Post failed: {error}",
                              severity="error")

    def action_move(self, dx: int, dy: int) -> None:
        self.canvas.move_cursor(dx, dy)

    def action_toggle(self) -> None:
        self.canvas.toggle_cursor()

    def action_clear(self) -> None:
        self.canvas.set_data(blank_screen(*self.canvas.data.shape))

    def action_invert(self) -> None:
        data = self.canvas.data
        self.canvas.set_data(np.where(data == ON, OFF, ON).astype(data.dtype))

    def action_rotate(self) -> None:
        self.canvas.set_data(np.ascontiguousarray(self.canvas.data.T))

    def action_flip_horizontal(self) -> None:
        self.canvas.set_data(np.ascontiguousarray(self.canvas.data[:, ::-1]))

    def action_flip_vertical(self) -> None:
        self.canvas.set_data(np.ascontiguousarray(self.canvas.data[::-1]))


if __name__ == "__main__":
    ClackTuiEditor().run()
