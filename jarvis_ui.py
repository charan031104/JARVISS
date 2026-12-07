"""Chat window and animation for Jarvis. Started by jarvis.py."""

import math
import queue
import random
import threading
import tkinter as tk
from tkinter.scrolledtext import ScrolledText

BG, PANEL, TEXT = "#050b14", "#0a1626", "#d8f3ff"
SIZE = 260

# state: (colour, spin speed, pulse strength, caption)
STATES = {
    "idle":      ("#1f7fa6", 0.6, 3,  'Say "Jarvis"'),
    "listening": ("#3dff9e", 1.8, 8,  "Listening..."),
    "thinking":  ("#ffc14d", 5.0, 5,  "Working..."),
    "speaking":  ("#35d6ff", 2.8, 20, "Speaking..."),
}


class Window:
    def __init__(self, events):
        self.events = events
        self.state = "idle"
        self.angle = 0.0
        self.tick = 0
        self.bars = [4.0] * 48

        self.root = root = tk.Tk()
        root.title("Jarvis")
        root.geometry("460x660")
        root.minsize(360, 480)
        root.configure(bg=BG)
        # X only minimises, so Jarvis keeps listening.
        root.protocol("WM_DELETE_WINDOW", root.iconify)

        self.canvas = tk.Canvas(root, width=SIZE, height=SIZE, bg=BG,
                                highlightthickness=0)
        self.canvas.pack(pady=(10, 0))
        self.caption = tk.Label(root, bg=BG, font=("Segoe UI", 11))
        self.caption.pack(pady=(0, 8))

        self.chat = ScrolledText(root, bg=PANEL, fg=TEXT, font=("Segoe UI", 11),
                                 wrap="word", relief="flat", padx=12, pady=10,
                                 state="disabled")
        self.chat.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.chat.tag_config("you", foreground="#3dff9e",
                             font=("Segoe UI", 10, "bold"))
        self.chat.tag_config("jarvis", foreground="#35d6ff",
                             font=("Segoe UI", 10, "bold"))

    def add_message(self, who, text):
        self.chat.configure(state="normal")
        self.chat.insert("end", ("You" if who == "you" else "Jarvis") + "\n", who)
        self.chat.insert("end", text + "\n\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(300, lambda: self.root.attributes("-topmost", False))

    def poll(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "state":
                self.state = value
            elif kind == "show":
                self.show()
            elif kind == "quit":
                self.root.after(500, self.root.destroy)
            else:
                self.add_message(kind, value)
        self.root.after(80, self.poll)

    def animate(self):
        colour, speed, pulse, caption = STATES[self.state]
        self.tick += 1
        self.angle = (self.angle + speed) % 360
        c, mid = self.canvas, SIZE / 2
        c.delete("all")

        def circle(radius, **options):
            c.create_oval(mid - radius, mid - radius, mid + radius, mid + radius,
                          **options)

        def arcs(radius, count, extent, turn, width):
            for i in range(count):
                c.create_arc(mid - radius, mid - radius, mid + radius, mid + radius,
                             start=turn + i * 360 / count, extent=extent,
                             style="arc", outline=colour, width=width)

        # sound-wave bars around the edge
        for i, old in enumerate(self.bars):
            if self.state == "speaking":
                target = random.uniform(3, 28)
            else:
                target = 4 + pulse * 0.5 * (1 + math.sin(self.tick / 5 + i / 2))
            self.bars[i] = length = old + (target - old) * 0.45
            a = math.radians(i * 360 / len(self.bars))
            c.create_line(mid + 94 * math.cos(a), mid + 94 * math.sin(a),
                          mid + (94 + length) * math.cos(a),
                          mid + (94 + length) * math.sin(a),
                          fill=colour, width=3)

        arcs(86, 3, 80, self.angle, 4)
        arcs(72, 5, 40, -self.angle * 1.6, 2)
        arcs(58, 2, 130, self.angle * 2.3, 6)
        circle(44, outline=colour, width=1)
        beat = math.sin(self.tick / (2 if self.state == "speaking" else 8))
        circle(24 + beat * pulse * 0.6, fill=colour, outline="")
        circle(10, fill=TEXT, outline="")

        self.caption.configure(text=caption, fg=colour)
        self.root.after(33, self.animate)


def run(worker, events, minimised=False):
    """Show the window and run `worker` (the voice loop) in the background."""
    window = Window(events)
    if minimised:
        window.root.iconify()
    threading.Thread(target=worker, daemon=True).start()
    window.poll()
    window.animate()
    window.root.mainloop()
