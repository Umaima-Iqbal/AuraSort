import tkinter as tk
from tkinter import filedialog, messagebox
import os, re, shutil, threading, datetime
from pathlib import Path
from collections import defaultdict

C = {
    "bg":         "#111318",
    "panel":      "#1C1F2B",
    "card":       "#252836",
    "border":     "#2E3248",
    "green":      "#00E676",
    "green_dark": "#00B85C",
    "white":      "#FFFFFF",
    "grey":       "#9BA3B8",
    "amber":      "#FFB300",
    "red":        "#FF5252",
    "log_bg":     "#0D0F16",
}

FONT_TITLE   = ("Consolas", 20, "bold")
FONT_SECTION = ("Consolas", 11, "bold")
FONT_BODY    = ("Consolas", 11)
FONT_BTN     = ("Consolas", 11, "bold")
FONT_SMALL   = ("Consolas", 9)
FONT_LOG     = ("Consolas", 11)
FONT_STATUS  = ("Consolas", 10)

CATEGORIES = {
    "Documents":   [".pdf",".docx",".doc",".txt",".rtf",".odt",".md",".csv",".xlsx",".xls",".pptx",".ppt"],
    "Images":      [".jpg",".jpeg",".png",".gif",".bmp",".svg",".webp",".tiff",".ico",".heic"],
    "Videos":      [".mp4",".avi",".mov",".mkv",".wmv",".flv",".webm",".m4v",".mpeg"],
    "Audio":       [".mp3",".wav",".flac",".aac",".ogg",".m4a",".wma",".opus"],
    "Archives":    [".zip",".rar",".7z",".tar",".gz",".bz2",".xz"],
    "Code":        [".py",".js",".html",".css",".java",".cpp",".c",".ts",".json",".xml",".php",".rb",".go"],
    "Executables": [".exe",".msi",".dmg",".deb",".rpm",".sh",".bat"],
    "Fonts":       [".ttf",".otf",".woff",".woff2"],
}

def clean_name(name):
    stem  = Path(name).stem
    ext   = Path(name).suffix.lower()
    clean = re.sub(r'[^\w\-]', '_', stem)
    clean = re.sub(r'_+', '_', clean).strip('_').lower()
    return f"{clean}{ext}"

def get_category(ext):
    ext = ext.lower()
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return "Miscellaneous"

def unique_path(dest):
    if not dest.exists():
        return dest
    i = 1
    while True:
        p = dest.parent / f"{dest.stem}_{i}{dest.suffix}"
        if not p.exists():
            return p
        i += 1

def scan(folder, do_rename, dry):
    fp    = Path(folder)
    moves = []
    stats = defaultdict(int)
    for entry in fp.iterdir():
        if not entry.is_file() or entry.name.startswith('.'):
            continue
        cat      = get_category(entry.suffix)
        new_name = clean_name(entry.name) if do_rename else entry.name
        dest     = unique_path(fp / cat / new_name)
        moves.append({"src": entry, "dest": dest, "dest_dir": fp / cat,
                      "cat": cat, "orig": entry.name, "new": dest.name,
                      "renamed": new_name != entry.name})
        stats[cat] += 1
    return moves, stats

def execute(moves, dry, log_cb):
    manifest = []
    errors   = []
    for m in moves:
        try:
            if not dry:
                m["dest_dir"].mkdir(exist_ok=True)
                shutil.move(str(m["src"]), str(m["dest"]))
                manifest.append({"from": str(m["dest"]), "to": str(m["src"])})
            arr  = "PREVIEW" if dry else "MOVED  "
            note = "  (renamed)" if m["renamed"] else ""
            log_cb(f"  {arr}  [{m['cat']:<13}]  {m['orig']}{note}",
                   "preview" if dry else "ok")
        except Exception as e:
            errors.append(str(e))
            log_cb(f"  ERROR    {m['orig']}: {e}", "err")
    return manifest, errors

def do_undo_moves(manifest, log_cb):
    for item in reversed(manifest):
        src  = Path(item["from"])
        dest = Path(item["to"])
        try:
            if src.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                log_cb(f"  RESTORED  {dest.name}", "ok")
            else:
                log_cb(f"  MISSING   {src.name}", "warn")
        except Exception as e:
            log_cb(f"  ERROR     {e}", "err")

class App:
    def __init__(self, root):
        self.root      = root
        self.folder    = ""
        self.dry_run   = tk.BooleanVar(value=False)
        self.do_rename = tk.BooleanVar(value=True)
        self.do_report = tk.BooleanVar(value=True)
        self.manifest  = []
        self.running   = False

        root.title("AuraSort  ·  Intelligent File Organizer  v4.0")
        root.geometry("1280x800")
        root.minsize(1000, 700)
        root.configure(bg=C["bg"])

        self._build()

        root.bind("<Control-o>", lambda _: self.pick_folder())
        root.bind("<Control-O>", lambda _: self.pick_folder())
        root.bind("<Control-Return>", lambda _: self.run())
        root.bind("<Control-z>", lambda _: self.do_undo())
        root.bind("<Control-Z>", lambda _: self.do_undo())

    def _build(self):

        top = tk.Frame(self.root, bg=C["panel"], height=68)
        top.pack(side="top", fill="x")
        top.pack_propagate(False)

        logo_frame = tk.Frame(top, bg=C["panel"])
        logo_frame.pack(side="left", padx=28, pady=14)
        tk.Label(logo_frame, text="Aura", font=FONT_TITLE,
                 bg=C["panel"], fg=C["green"]).pack(side="left")
        tk.Label(logo_frame, text="Sort", font=FONT_TITLE,
                 bg=C["panel"], fg=C["white"]).pack(side="left")
        tk.Label(logo_frame, text="    Intelligent File Organizer",
                 font=FONT_BODY, bg=C["panel"], fg=C["grey"]).pack(side="left", pady=(4,0))

        badge_frame = tk.Frame(top, bg=C["panel"])
        badge_frame.pack(side="right", padx=20)
        for t in ["PURE PYTHON", "ZERO DEPS", "UNDO SUPPORT"]:
            tk.Label(badge_frame, text=f"  {t}  ",
                     font=FONT_SMALL,
                     bg=C["card"], fg=C["green"],
                     pady=5, relief="flat",
                     highlightbackground=C["border"],
                     highlightthickness=1
                     ).pack(side="right", padx=4)

        body = tk.Frame(self.root, bg=C["bg"])
        body.pack(side="top", fill="both", expand=True)

        left = tk.Frame(body, bg=C["panel"], width=340)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self._build_left(left)

        tk.Frame(body, bg=C["border"], width=1).pack(side="left", fill="y")

        right = tk.Frame(body, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)
        self._build_log(right)

        bot = tk.Frame(self.root, bg=C["panel"], height=42)
        bot.pack(side="bottom", fill="x")
        bot.pack_propagate(False)

        self.dot = tk.Label(bot, text="●", font=FONT_SECTION,
                            bg=C["panel"], fg=C["green"])
        self.dot.pack(side="left", padx=(16,6))
        self.stxt = tk.Label(bot,
                             text="Ready  |  Ctrl+O Folder  ·  Ctrl+↵ Run  ·  Ctrl+Z Undo",
                             font=FONT_STATUS, bg=C["panel"], fg=C["grey"])
        self.stxt.pack(side="left")
        self.fcnt = tk.Label(bot, text="0 files processed",
                             font=FONT_STATUS, bg=C["panel"], fg=C["green"])
        self.fcnt.pack(side="right", padx=20)

    def _build_left(self, parent):

        btn_area = tk.Frame(parent, bg=C["panel"])
        btn_area.pack(side="bottom", fill="x", padx=16, pady=12)

        self.run_btn = self._make_btn(
            btn_area, "  ▶  RUN AURASORT   Ctrl+↵", self.run, primary=True)
        self.run_btn.pack(fill="x", pady=(0,6))

        self._make_btn(
            btn_area, "  ↩  UNDO LAST SORT  Ctrl+Z", self.do_undo).pack(fill="x", pady=(0,6))

        self._make_btn(
            btn_area, "  🗑  CLEAR LOG", self.clear_log).pack(fill="x")

        # Divider above buttons
        tk.Frame(parent, bg=C["border"], height=1).pack(
            side="bottom", fill="x", padx=16, pady=(0,4))

        canvas = tk.Canvas(parent, bg=C["panel"], bd=0,
                           highlightthickness=0)
        canvas.pack(side="top", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=C["panel"])
        win = canvas.create_window((0,0), window=inner, anchor="nw")

        def on_resize(e):
            canvas.itemconfig(win, width=e.width)
        canvas.bind("<Configure>", on_resize)
        inner.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))

        p = {"padx": 16, "pady": 4, "fill": "x"}

        self._sec(inner, "01   TARGET FOLDER")

        self.folder_lbl = tk.Label(inner,
                                   text="No folder selected",
                                   font=FONT_BODY,
                                   bg=C["card"], fg=C["white"],
                                   wraplength=290, justify="left",
                                   padx=12, pady=10, anchor="w",
                                   highlightbackground=C["border"],
                                   highlightthickness=1)
        self.folder_lbl.pack(**p)

        self._make_btn(inner, "📂   SELECT FOLDER     Ctrl+O",
                       self.pick_folder).pack(**p)

        tk.Frame(inner, bg=C["border"], height=1).pack(
            fill="x", padx=16, pady=12)

        self._sec(inner, "02   OPTIONS")

        self._chk(inner, self.dry_run,
                  "DRY RUN MODE",
                  "Preview only — no files moved")
        self._chk(inner, self.do_rename,
                  "AUTO-RENAME FILES",
                  "Lowercase, replace spaces with underscores")
        self._chk(inner, self.do_report,
                  "GENERATE HTML REPORT",
                  "Save full report after sorting")

        tk.Frame(inner, bg=C["border"], height=1).pack(
            fill="x", padx=16, pady=12)

        self._sec(inner, "03   CATEGORIES")

        cat_box = tk.Frame(inner, bg=C["card"],
                           highlightbackground=C["border"],
                           highlightthickness=1)
        cat_box.pack(padx=16, pady=4, fill="x")

        for cat, exts in CATEGORIES.items():
            row = tk.Frame(cat_box, bg=C["card"])
            row.pack(fill="x", padx=12, pady=5)
            tk.Label(row, text=f"▸   {cat}",
                     font=FONT_BODY,
                     bg=C["card"], fg=C["white"],
                     width=14, anchor="w").pack(side="left")
            tk.Label(row, text=f"{len(exts)} types",
                     font=FONT_BODY,
                     bg=C["card"], fg=C["grey"]).pack(side="left")

        tk.Frame(inner, bg=C["panel"], height=8).pack()

    def _build_log(self, parent):
        # Log header
        hdr = tk.Frame(parent, bg=C["panel"], height=46)
        hdr.pack(side="top", fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="   ACTIVITY LOG",
                 font=FONT_SECTION,
                 bg=C["panel"], fg=C["white"],
                 anchor="w").pack(side="left", padx=8, pady=12)
        tk.Label(hdr, text="Real-time output of every file operation  ",
                 font=FONT_SMALL, bg=C["panel"], fg=C["grey"]).pack(
                     side="right", pady=12)

        tk.Frame(parent, bg=C["border"], height=1).pack(fill="x")

        wrap = tk.Frame(parent, bg=C["log_bg"])
        wrap.pack(fill="both", expand=True)

        self.log = tk.Text(
            wrap,
            bg=C["log_bg"], fg=C["white"],
            font=FONT_LOG,
            relief="flat", bd=0,
            padx=24, pady=16,
            state="disabled",
            wrap="word",
            insertbackground=C["green"],
            selectbackground=C["card"],
        )
        sb = tk.Scrollbar(wrap, command=self.log.yview,
                          bg=C["panel"], troughcolor=C["bg"],
                          activebackground=C["green"])
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.config(yscrollcommand=sb.set)

        self.log.tag_config("ok",      foreground=C["green"])
        self.log.tag_config("preview", foreground=C["grey"])
        self.log.tag_config("warn",    foreground=C["amber"])
        self.log.tag_config("err",     foreground=C["red"])
        self.log.tag_config("header",  foreground=C["green"],
                            font=("Consolas", 12, "bold"))
        self.log.tag_config("dim",     foreground=C["grey"])

        self.log_write("AuraSort —  Ready", "header")
        self.log_write("─" * 55, "dim")
        self.log_write("1. Select a folder using SELECT FOLDER or Ctrl+O", "dim")
        self.log_write("2. Enable DRY RUN to preview before moving", "dim")
        self.log_write("3. Click RUN AURASORT to sort your files", "dim")
        self.log_write("4. Press Ctrl+Z to undo at any time", "dim")
        self.log_write("", "dim")

    def _sec(self, parent, text):
        tk.Label(parent, text=text,
                 font=FONT_SECTION,
                 bg=C["panel"], fg=C["green"],
                 padx=16, anchor="w"
                 ).pack(fill="x", pady=(10,4))

    def _make_btn(self, parent, text, cmd, primary=False):
        bg  = C["green"]      if primary else C["card"]
        fg  = "#000000"       if primary else C["white"]
        abg = C["green_dark"] if primary else C["border"]
        b = tk.Button(parent, text=text, command=cmd,
                      bg=bg, fg=fg,
                      font=FONT_BTN,
                      relief="flat", pady=12,
                      cursor="hand2", anchor="w",
                      padx=14,
                      activebackground=abg,
                      activeforeground=fg, bd=0)
        b.bind("<Enter>", lambda e: b.config(bg=abg))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    def _chk(self, parent, var, label, tip):
        frm = tk.Frame(parent, bg=C["panel"])
        frm.pack(fill="x", padx=16, pady=4)
        def toggle():
            cb.config(fg=C["green"] if var.get() else C["grey"])
        cb = tk.Checkbutton(frm, variable=var, command=toggle,
                            text=f"  {label}",
                            font=FONT_SECTION,
                            bg=C["panel"],
                            fg=C["green"] if var.get() else C["grey"],
                            selectcolor=C["card"],
                            activebackground=C["panel"],
                            activeforeground=C["green"],
                            anchor="w", relief="flat",
                            highlightthickness=0, bd=0, cursor="hand2")
        cb.pack(fill="x")
        tk.Label(frm, text=f"     {tip}",
                 font=FONT_SMALL,
                 bg=C["panel"], fg=C["grey"]).pack(fill="x")
    def log_write(self, msg, tag="dim"):
        self.log.config(state="normal")
        self.log.insert(tk.END, msg + "\n", tag)
        self.log.see(tk.END)
        self.log.config(state="disabled")
        self.root.update_idletasks()

    def set_status(self, msg, kind="ok", files=None):
        col = {"ok": C["green"], "warn": C["amber"],
               "error": C["red"], "work": C["amber"]}
        self.dot.config(fg=col.get(kind, C["grey"]))
        self.stxt.config(text=msg)
        if files is not None:
            self.fcnt.config(text=f"{files:,} files processed")
        self.root.update_idletasks()

    # ── ACTIONS ───────────────────────────────────────────────────────────────
    def pick_folder(self):
        path = filedialog.askdirectory(title="Select folder to organize")
        if not path:
            return
        self.folder = path
        try:
            count = sum(1 for e in Path(path).iterdir() if e.is_file())
        except Exception:
            count = 0
        # Shorten path for display
        display = path if len(path) < 38 else "..." + path[-35:]
        self.folder_lbl.config(text=display)
        self.set_status(f"Folder selected — {count} files found", "ok")
        self.log_write("")
        self.log_write("FOLDER SELECTED", "header")
        self.log_write(f"  Path:   {path}", "dim")
        self.log_write(f"  Files:  {count} files ready to sort", "ok")
        self.log_write("")

    def run(self):
        if self.running:
            return
        if not self.folder or not os.path.isdir(self.folder):
            messagebox.showwarning("No Folder",
                                   "Please select a folder first.")
            return
        self.running = True
        self.run_btn.config(text="  ⏳  RUNNING...",
                            state="disabled",
                            bg=C["card"], fg=C["grey"])
        self.set_status("Sorting files...", "work")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        dry    = self.dry_run.get()
        rename = self.do_rename.get()
        start  = datetime.datetime.now()

        self.log_write("━" * 55, "header")
        mode = "DRY RUN — Preview Only" if dry else "LIVE — Moving Files Now"
        self.log_write(f"  AURASORT STARTED  ·  {mode}", "header")
        self.log_write(f"  {start.strftime('%Y-%m-%d %H:%M:%S')}", "dim")
        self.log_write("━" * 55, "header")
        self.log_write("")

        try:
            moves, stats = scan(self.folder, rename, dry)
            total = len(moves)

            if total == 0:
                self.log_write("  No files found to sort.", "warn")
                self.log_write("  Folder may already be organized or empty.", "warn")
                self.root.after(0, self._done)
                return

            self.log_write(f"  SCAN COMPLETE — {total} files found", "ok")
            self.log_write("")
            self.log_write("  BREAKDOWN:", "header")
            for cat, cnt in sorted(stats.items(), key=lambda x: -x[1]):
                pct = int(cnt / total * 22)
                bar = "█" * pct + "░" * (22 - pct)
                self.log_write(f"    {cat:<14}  {bar}  {cnt} files", "dim")
            self.log_write("")
            self.log_write("  FILE OPERATIONS:", "header")

            manifest, errors = execute(moves, dry, self.log_write)
            elapsed   = (datetime.datetime.now() - start).total_seconds()
            err_count = len(errors)

            self.log_write("")
            self.log_write("━" * 55, "header")
            label = "DRY RUN COMPLETE" if dry else "SORT COMPLETE ✓"
            self.log_write(f"  {label}", "header")
            self.log_write(
                f"  {total} files  ·  {err_count} errors  ·  {elapsed:.2f}s",
                "dim")

            if not dry:
                self.manifest = manifest
                self.log_write("  Press Ctrl+Z to undo all moves", "ok")
                if self.do_report.get():
                    rp = Path(self.folder) / \
                         f"AuraSort_Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                    rp.write_text(
                        self._html(moves, stats, errors, elapsed),
                        encoding="utf-8")
                    self.log_write(f"  Report saved: {rp.name}", "ok")

            self.log_write("━" * 55, "header")

            self.root.after(0, lambda: self.set_status(
                f"{'Preview' if dry else 'Done'} — {total} files  ·  "
                f"{err_count} errors  ·  {elapsed:.2f}s",
                "warn" if err_count else "ok", files=total))

            if not dry:
                self.root.after(100, lambda: messagebox.showinfo(
                    "Sort Complete ✓",
                    f"AuraSort finished!\n\n"
                    f"Files moved:    {total}\n"
                    f"Categories:     {len(stats)}\n"
                    f"Errors:         {err_count}\n"
                    f"Time:           {elapsed:.2f}s\n\n"
                    f"Press Ctrl+Z to undo."))

        except PermissionError as e:
            self.log_write(f"  PERMISSION ERROR: {e}", "err")
            self.root.after(0, lambda: messagebox.showerror(
                "Permission Denied", str(e)))
            self.root.after(0, lambda: self.set_status("Permission error", "error"))
        except Exception as e:
            self.log_write(f"  ERROR: {e}", "err")
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
            self.root.after(0, lambda: self.set_status("Error occurred", "error"))
        finally:
            self.root.after(0, self._done)

    def _done(self):
        self.running = False
        self.run_btn.config(
            text="  ▶  RUN AURASORT   Ctrl+↵",
            state="normal", bg=C["green"], fg="#000000")

    def do_undo(self):
        if not self.manifest:
            messagebox.showinfo("Nothing to Undo",
                                "No sort to undo yet.")
            return
        if not messagebox.askyesno(
                "Confirm Undo",
                f"Restore {len(self.manifest)} files to original locations?"):
            return
        self.log_write("")
        self.log_write("━" * 55, "header")
        self.log_write("  UNDOING LAST SORT", "header")
        self.log_write("━" * 55, "header")
        do_undo_moves(self.manifest, self.log_write)
        self.manifest = []
        self.log_write("")
        self.log_write("  UNDO COMPLETE", "header")
        self.set_status("Undo complete — files restored", "ok")
        messagebox.showinfo("Undo Complete ✓",
                            "All files restored to original locations.")

    def clear_log(self):
        self.log.config(state="normal")
        self.log.delete("1.0", tk.END)
        self.log.config(state="disabled")
        self.log_write("Log cleared — ready", "dim")

    def _html(self, moves, stats, errors, elapsed):
        now   = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        total = len(moves)
        rows  = "".join(
            f'<tr><td>{m["orig"]}</td>'
            f'<td style="color:#00E676">{m["new"]}</td>'
            f'<td style="color:#00E676">{m["cat"]}</td></tr>'
            for m in moves)
        cats = "".join(
            f'<tr><td style="color:#00E676">{c}</td><td>{n}</td></tr>'
            for c, n in sorted(stats.items(), key=lambda x: -x[1]))
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>AuraSort Report — {now}</title>
<style>
body{{font-family:Consolas,monospace;background:#111318;color:#9BA3B8;padding:40px}}
h1{{color:#00E676;border-bottom:1px solid #2E3248;padding-bottom:12px}}
h2{{color:#00E676;margin-top:28px}}
.meta{{color:#555;font-size:13px;margin-bottom:24px}}
table{{width:100%;border-collapse:collapse;margin-top:10px}}
th{{background:#1C1F2B;color:#00E676;padding:12px;text-align:left;font-size:13px}}
td{{padding:10px 12px;border-bottom:1px solid #252836;color:#fff;font-size:13px}}
.s{{display:inline-block;margin:0 14px 14px 0;background:#1C1F2B;
    padding:16px 24px;border:1px solid #2E3248}}
.n{{font-size:32px;color:#00E676;display:block}}
.l{{font-size:11px;color:#9BA3B8}}
</style></head><body>
<h1>⚡ AuraSort Report</h1>
<div class="meta">Generated: {now} | Duration: {elapsed:.2f}s | Folder: {self.folder}</div>
<div>
<div class="s"><span class="n">{total}</span><span class="l">FILES MOVED</span></div>
<div class="s"><span class="n">{len(stats)}</span><span class="l">CATEGORIES</span></div>
<div class="s"><span class="n">{len(errors)}</span><span class="l">ERRORS</span></div>
</div>
<h2>Categories</h2>
<table><tr><th>Category</th><th>Files</th></tr>{cats}</table>
<h2>All Files</h2>
<table><tr><th>Original Name</th><th>New Name</th><th>Category</th></tr>{rows}</table>
</body></html>"""


if __name__ == "__main__":
    root = tk.Tk()
    try:
        root.tk.call('tk', 'scaling', 1.25)
    except Exception:
        pass
    App(root)
    root.mainloop()