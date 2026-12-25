"""GTK chat window, with worker-thread streaming and in-memory conversation."""
import queue
import threading
from gi.repository import Gtk, Gdk, GLib, Pango
from ollama_client import MODEL, SYSTEM_PROMPT, OllamaError, stream_chat

class ChatWindow(Gtk.Window):
    def __init__(self, pet, avatar_draw):
        super().__init__(title="Hapana • Local chat")
        self.pet = pet
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.events = queue.Queue()
        self.busy = False
        self.pending = ""
        self.partial = ""
        self.set_default_size(430, 540)
        self.set_size_request(320, 360)
        self.set_icon_name("hapana")
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", self.on_close)
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("Hapana")
        header.set_subtitle("Local AI companion")
        self.set_titlebar(header)
        self.clear_button = Gtk.Button.new_from_icon_name("document-new-symbolic", Gtk.IconSize.BUTTON)
        self.clear_button.set_tooltip_text("New conversation")
        self.clear_button.connect("clicked", self.clear_chat)
        header.pack_end(self.clear_button)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(14)
        self.add(root)
        info = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        root.pack_start(info, False, False, 0)
        avatar = Gtk.DrawingArea()
        avatar.set_size_request(66, 72)
        avatar.connect("draw", avatar_draw)
        info.pack_start(avatar, False, False, 0)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        labels.set_valign(Gtk.Align.CENTER)
        info.pack_start(labels, True, True, 0)
        name = Gtk.Label()
        name.set_markup("<b>Hapana Mini</b>")
        name.set_xalign(0)
        labels.pack_start(name, False, False, 0)
        subtitle = Gtk.Label(label="Llama 3.2  ·  3B  ·  Ollama")
        subtitle.set_xalign(0)
        subtitle.get_style_context().add_class("dim-label")
        labels.pack_start(subtitle, False, False, 0)
        self.spinner = Gtk.Spinner()
        self.spinner.set_valign(Gtk.Align.CENTER)
        info.pack_end(self.spinner, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_shadow_type(Gtk.ShadowType.IN)
        root.pack_start(scroll, True, True, 0)
        self.view = Gtk.TextView()
        self.view.set_editable(False)
        self.view.set_cursor_visible(False)
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.set_left_margin(14)
        self.view.set_right_margin(14)
        self.view.set_top_margin(12)
        self.view.set_bottom_margin(12)
        self.view.set_pixels_above_lines(2)
        self.view.set_pixels_below_lines(2)
        scroll.add(self.view)
        self.buffer = self.view.get_buffer()
        self.buffer.create_tag("speaker", weight=Pango.Weight.BOLD)
        self.buffer.create_tag("note", style=Pango.Style.ITALIC)
        self.end_mark = self.buffer.create_mark("end", self.buffer.get_end_iter(), False)
        self.status = Gtk.Label(label="Ready to chat • On-device connection")
        self.status.set_xalign(0)
        self.status.set_line_wrap(True)
        self.status.get_style_context().add_class("dim-label")
        root.pack_start(self.status, False, False, 0)
        composer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.pack_end(composer, False, False, 0)
        input_scroll = Gtk.ScrolledWindow()
        input_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        input_scroll.set_shadow_type(Gtk.ShadowType.IN)
        input_scroll.set_min_content_height(64)
        self.input = Gtk.TextView()
        self.input.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.input.set_left_margin(9)
        self.input.set_right_margin(9)
        self.input.set_top_margin(7)
        self.input.set_bottom_margin(7)
        self.input.set_tooltip_text("Type a message. Enter sends; Shift+Enter adds a new line.")
        self.input.connect("key-press-event", self.on_key)
        input_scroll.add(self.input)
        composer.pack_start(input_scroll, True, True, 0)
        self.send = Gtk.Button(label="Send")
        self.send.get_style_context().add_class("suggested-action")
        self.send.set_valign(Gtk.Align.FILL)
        self.send.connect("clicked", self.send_message)
        composer.pack_end(self.send, False, False, 0)
        self.input.get_buffer().connect("changed", lambda *_: self.update_controls())
        self.welcome()
        self.update_controls()
        GLib.timeout_add(50, self.drain_events)

    def show_chat(self):
        self.show_all()
        self.present()
        self.input.grab_focus()

    def on_close(self, *_):
        self.hide()
        return True

    def append(self, text, tag=None):
        end = self.buffer.get_end_iter()
        if tag:
            self.buffer.insert_with_tags_by_name(end, text, tag)
        else:
            self.buffer.insert(end, text)
        self.buffer.move_mark(self.end_mark, self.buffer.get_end_iter())
        self.view.scroll_mark_onscreen(self.end_mark)

    def welcome(self):
        self.append("Hapana\n", "speaker")
        self.append("Hi! I'm your little learning companion. Ask me anything.\n\n")

    def get_input(self):
        b = self.input.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), True).strip()

    def update_controls(self):
        self.send.set_sensitive(not self.busy and bool(self.get_input()))
        self.clear_button.set_sensitive(not self.busy)
        return False

    def on_key(self, _widget, event):
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not event.state & Gdk.ModifierType.SHIFT_MASK:
            if not self.busy:
                self.send_message()
            return True
        return False

    def clear_chat(self, *_):
        if self.busy:
            return
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.buffer.set_text("")
        self.welcome()
        self.status.set_text("New conversation • Ready to chat")
        self.input.grab_focus()

    def send_message(self, *_):
        if self.busy:
            return
        prompt = self.get_input()
        if not prompt:
            return
        self.busy = True
        self.pending = prompt
        self.partial = ""
        self.append("You\n", "speaker")
        self.append(prompt + "\n\n")
        self.append("Hapana\n", "speaker")
        self.input.get_buffer().set_text("")
        self.status.set_text("Thinking… The first response may take a little while.")
        self.spinner.start()
        self.pet.say("Thinking…", 300)
        self.update_controls()
        payload = self.messages + [{"role": "user", "content": prompt}]
        threading.Thread(target=self.worker, args=(payload,), daemon=True).start()

    def worker(self, payload):
        # All GTK updates happen on the main thread, never in this worker.
        try:
            for text in stream_chat(payload):
                self.events.put(("chunk", text))
            self.events.put(("done", ""))
        except OllamaError as exc:
            self.events.put(("error", str(exc)))
        except Exception as exc:
            self.events.put(("error", "Unexpected local connection error: " + str(exc)[:300]))

    def finish(self, error=None):
        if error:
            if self.partial:
                self.append("\n")
            self.append("Could not complete answer: " + error + "\n\n", "note")
            self.status.set_text("Connection error • You can retry")
            # Restore the unsent prompt only if the user has not started a new draft.
            if not self.get_input():
                self.input.get_buffer().set_text(self.pending)
            self.pet.say("Check Ollama", 4)
        else:
            answer = self.partial or "(No text returned.)"
            if not self.partial:
                self.append(answer, "note")
            self.messages.extend([{"role": "user", "content": self.pending},
                                  {"role": "assistant", "content": answer}])
            self.append("\n\n")
            self.status.set_text("Ready • Conversation kept in this session")
            self.pet.say("Answer ready!", 4)
            self.pet.happy_until = __import__("time").monotonic() + 1.2
        self.pending = ""
        self.partial = ""
        self.busy = False
        self.spinner.stop()
        self.update_controls()

    def drain_events(self):
        chunks = []
        for _ in range(250):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "chunk":
                chunks.append(value)
            else:
                if chunks:
                    self.flush_chunks(chunks)
                    chunks = []
                self.finish(value if kind == "error" else None)
        if chunks:
            self.flush_chunks(chunks)
        return True

    def flush_chunks(self, chunks):
        text = "".join(chunks)
        if not self.partial:
            self.status.set_text("Replying…")
        self.partial += text
        self.append(text)
