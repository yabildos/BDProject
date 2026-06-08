import tkinter as tk
from tkinter import messagebox
from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra.query import ConsistencyLevel
import uuid
from datetime import datetime

NODES, KEYSPACE = ['127.0.0.1', '127.0.0.2', '127.0.0.3'], 'cinema'
BG, CARD, FG, DIM, ACC = "#f7f7f5", "#ffffff", "#111111", "#888888", "#111111"

def fmt(dt): return dt.strftime("%d %b %Y  %H:%M") if dt else ""

def connect():
    p = ExecutionProfile(load_balancing_policy=DCAwareRoundRobinPolicy(local_dc='dc1'),
                         consistency_level=ConsistencyLevel.QUORUM)
    c = Cluster(NODES, execution_profiles={EXEC_PROFILE_DEFAULT: p})
    return c, c.connect(KEYSPACE)

try:
    cluster, session = connect()
except Exception as e:
    tk.Tk().withdraw(); messagebox.showerror("Error", f"Cannot connect.\n{e}"); raise SystemExit(1)

# ── widget helpers ────────────────────────────────────────────────────────────
def W(parent, w=900, h=500, title=""):
    t = tk.Toplevel(parent); t.title(title); t.geometry(f"{w}x{h}")
    t.configure(bg=BG); t.resizable(False, False); t.grab_set(); t.lift(); t.focus_force()
    return t

def lbl(p, text, size=9, color=DIM, **kw):
    return tk.Label(p, text=text, bg=p.cget("bg"), fg=color, font=("Georgia", size), **kw)

def entry(p, w=36):
    return tk.Entry(p, width=w, relief="flat", bg=CARD, fg=FG, font=("Georgia", 10),
                    insertbackground=FG, highlightthickness=1,
                    highlightbackground="#d0d0d0", highlightcolor=FG)

def btn(p, text, cmd, danger=False):
    c = "#bb2222" if danger else ACC
    return tk.Button(p, text=text, command=cmd, relief="flat", bg=c, fg="white",
                     font=("Georgia", 10), padx=14, pady=5, cursor="hand2",
                     activebackground="#991111" if danger else "#333", activeforeground="white", bd=0)

def ghost(p, text, cmd):
    return tk.Button(p, text=text, command=cmd, relief="flat", bg=BG, fg=DIM,
                     font=("Georgia", 10), padx=10, pady=4, cursor="hand2",
                     activebackground="#ececea", activeforeground=FG, bd=0)

def listbox(p, h=8, multi=False):
    f = tk.Frame(p, bg="#d8d8d4", padx=1, pady=1)
    lb = tk.Listbox(f, height=h, relief="flat", bg=CARD, fg=FG, font=("Courier New", 10),
                    selectbackground="#e4e4e0", selectforeground=FG,
                    activestyle="none", highlightthickness=0, bd=0,
                    selectmode="extended" if multi else "browse")
    sb = tk.Scrollbar(f, orient="vertical", command=lb.yview, relief="flat",
                      troughcolor=BG, bd=0, width=7)
    lb.config(yscrollcommand=sb.set); lb.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y"); return f, lb

def divider(p): tk.Frame(p, bg="#e0e0dc", height=1).pack(fill="x", pady=10)

def two_col(win, left_w=360):
    """Returns (left_frame, right_frame) — same layout as MakeWin."""
    L = tk.Frame(win, bg=BG, width=left_w); L.pack(side="left", fill="y", padx=20, pady=20); L.pack_propagate(False)
    R = tk.Frame(win, bg=BG); R.pack(side="left", fill="both", expand=True, padx=(0, 20), pady=20)
    return L, R

def seat_grid(parent, seats, selected, on_click):
    """Render seat buttons into parent frame."""
    for w in parent.winfo_children(): w.destroy()
    for i, r in enumerate(seats):
        free = not r.is_reserved
        sel  = free and r.seat_number == selected
        tk.Button(parent, text=str(r.seat_number),
                  command=(lambda n=r.seat_number: on_click(n)) if free else lambda: None,
                  bg=ACC if sel else (CARD if free else "#eeeeea"),
                  fg="white" if sel else (FG if free else "#bbbbbb"),
                  font=("Courier New", 9), relief="flat", bd=0, width=3, pady=4,
                  cursor="hand2" if free else "arrow",
                  activebackground="#e4e4e0"
                  ).grid(row=i // 10, column=i % 10, padx=2, pady=2)

def load_active(email):
    rows = list(session.execute(
        "SELECT reservation_id,reserved_at,movie_title,seat_number,show_time,screening_id,status "
        "FROM reservations_by_customer WHERE customer_email=%s", (email,)))
    return [r for r in rows if r.status == 'active']

def do_cancel(res, email):
    session.execute("UPDATE reservations SET status='cancelled' WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
                    (res.screening_id, res.seat_number, res.reservation_id))
    session.execute("UPDATE reservations_by_customer SET status='cancelled' WHERE customer_email=%s AND reserved_at=%s AND reservation_id=%s",
                    (email, res.reserved_at, res.reservation_id))
    session.execute("UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
                    (res.screening_id, res.seat_number))

def res_line(r): return f"  {r.movie_title:<36}  Seat {r.seat_number:<3}   {fmt(r.show_time)}"

# ── Make ──────────────────────────────────────────────────────────────────────
class MakeWin:
    def __init__(self, p):
        self.w = W(p, 900, 500, "Make reservation")
        self.screenings, self.seats, self.scr, self.seat = [], [], [], None
        left, right = two_col(self.w, 400)

        lbl(left, "Screening", anchor="w").pack(fill="x")
        fl, self.lb_scr = listbox(left, 9); fl.pack(fill="x", pady=(3, 6))
        ghost(left, "Load seats →", self._load_seats).pack(fill="x")
        divider(left)
        lbl(left, "Name", anchor="w").pack(fill="x")
        self.en = entry(left, 40); self.en.pack(fill="x", pady=(2, 6))
        lbl(left, "Email", anchor="w").pack(fill="x")
        self.ee = entry(left, 40); self.ee.pack(fill="x", pady=(2, 8))
        btn(left, "Confirm reservation", self._confirm).pack(fill="x")

        lbl(right, "Seats", anchor="w").pack(fill="x")
        divider(right)
        self.grid = tk.Frame(right, bg=BG); self.grid.pack(fill="both", expand=True)
        lbl(self.grid, "Select a screening first", 10, anchor="center").pack(expand=True)
        self._load_screenings()

    def _load_screenings(self):
        self.lb_scr.delete(0, "end")
        try:
            self.screenings = sorted(session.execute(
                "SELECT screening_id,movie_title,hall,show_time FROM screenings_by_id"),
                key=lambda r: r.show_time)
            for r in self.screenings:
                self.lb_scr.insert("end", f"  {r.movie_title:<36}  {r.hall:<6}  {fmt(r.show_time)}")
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _load_seats(self):
        sel = self.lb_scr.curselection()
        if not sel: messagebox.showwarning("", "Select a screening.", parent=self.w); return
        self.scr = self.screenings[sel[0]]; self.seat = None
        try:
            self.seats = sorted(session.execute(
                "SELECT seat_number,is_reserved FROM seats WHERE screening_id=%s",
                (self.scr.screening_id,)), key=lambda r: r.seat_number)
            seat_grid(self.grid, self.seats, self.seat, self._pick)
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _pick(self, n):
        self.seat = n; seat_grid(self.grid, self.seats, self.seat, self._pick)

    def _confirm(self):
        if not self.scr:  messagebox.showwarning("", "Select a screening.", parent=self.w); return
        if not self.seat: messagebox.showwarning("", "Select a seat.", parent=self.w); return
        name, email = self.en.get().strip(), self.ee.get().strip()
        if not name or not email: messagebox.showwarning("", "Name and email required.", parent=self.w); return
        try:
            if not session.execute(
                    "UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
                    (self.scr.screening_id, self.seat)).one().applied:
                messagebox.showerror("", "Seat just taken!", parent=self.w); return
            rid, now = uuid.uuid4(), datetime.now()
            session.execute("INSERT INTO reservations (reservation_id,screening_id,seat_number,customer_name,customer_email,reserved_at,updated_at,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                            (rid, self.scr.screening_id, self.seat, name, email, now, now, 'active'))
            session.execute("INSERT INTO reservations_by_customer (customer_email,reserved_at,reservation_id,screening_id,seat_number,movie_title,hall,show_time,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                            (email, now, rid, self.scr.screening_id, self.seat, self.scr.movie_title, self.scr.hall, self.scr.show_time, 'active'))
            messagebox.showinfo("Done", f"Seat {self.seat} booked!\n{self.scr.movie_title}", parent=self.w)
            self.w.destroy()
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

# ── Update ────────────────────────────────────────────────────────────────────
class UpdateWin:
    def __init__(self, p):
        self.w = W(p, 900, 500, "Update reservation")
        self.reservations, self.free_seats, self.res = [], [], None
        left, right = two_col(self.w, 400)

        lbl(left, "Email", anchor="w").pack(fill="x")
        ef = tk.Frame(left, bg=BG); ef.pack(fill="x", pady=(2, 8))
        self.e = entry(ef, 30); self.e.pack(side="left")
        btn(ef, "Load", self._load).pack(side="left", padx=(6, 0))

        lbl(left, "Active reservations", anchor="w").pack(fill="x")
        fl, self.lb_r = listbox(left, 7); fl.pack(fill="x", pady=(3, 6))
        ghost(left, "Show free seats →", self._load_seats).pack(fill="x")

        lbl(right, "Free seats", anchor="w").pack(fill="x")
        divider(right)
        self.grid = tk.Frame(right, bg=BG); self.grid.pack(fill="both", expand=True)
        lbl(self.grid, "Select a reservation first", 10, anchor="center").pack(expand=True)
        btn(left, "Update seat", self._update).pack(fill="x", pady=(10, 0))

    def _load(self):
        email = self.e.get().strip()
        if not email: return
        try:
            self.reservations = load_active(email)
            self.lb_r.delete(0, "end")
            for r in self.reservations: self.lb_r.insert("end", res_line(r))
            if not self.reservations: messagebox.showinfo("", "No active reservations.", parent=self.w)
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _load_seats(self):
        sel = self.lb_r.curselection()
        if not sel: messagebox.showwarning("", "Select a reservation.", parent=self.w); return
        self.res = self.reservations[sel[0]]; self.picked = None
        try:
            raw = sorted(session.execute(
                "SELECT seat_number,is_reserved FROM seats WHERE screening_id=%s",
                (self.res.screening_id,)), key=lambda r: r.seat_number)
            self.free_seats = raw
            seat_grid(self.grid, raw, None, self._pick)
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _pick(self, n):
        self.picked = n; seat_grid(self.grid, self.free_seats, n, self._pick)

    def _update(self):
        if not self.res: messagebox.showwarning("", "Load seats first.", parent=self.w); return
        if not getattr(self, 'picked', None): messagebox.showwarning("", "Select a new seat.", parent=self.w); return
        new, email = self.picked, self.e.get().strip()
        try:
            if not session.execute("UPDATE seats SET is_reserved=true WHERE screening_id=%s AND seat_number=%s IF is_reserved=false",
                                   (self.res.screening_id, new)).one().applied:
                messagebox.showerror("", "Seat just taken!", parent=self.w); return
            session.execute("UPDATE seats SET is_reserved=false WHERE screening_id=%s AND seat_number=%s",
                            (self.res.screening_id, self.res.seat_number))
            old = session.execute("SELECT * FROM reservations WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
                                  (self.res.screening_id, self.res.seat_number, self.res.reservation_id)).one()
            if old:
                session.execute("DELETE FROM reservations WHERE screening_id=%s AND seat_number=%s AND reservation_id=%s",
                                (self.res.screening_id, self.res.seat_number, self.res.reservation_id))
                session.execute("INSERT INTO reservations (reservation_id,screening_id,seat_number,customer_name,customer_email,reserved_at,updated_at,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                                (old.reservation_id, self.res.screening_id, new, old.customer_name, old.customer_email, old.reserved_at, datetime.now(), 'active'))
            session.execute("UPDATE reservations_by_customer SET seat_number=%s WHERE customer_email=%s AND reserved_at=%s AND reservation_id=%s",
                            (new, email, self.res.reserved_at, self.res.reservation_id))
            messagebox.showinfo("Done", f"Seat changed to {new}.", parent=self.w); self.w.destroy()
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

# ── See ───────────────────────────────────────────────────────────────────────
class SeeWin:
    def __init__(self, p):
        self.w = W(p, 900, 500, "My reservations")
        left, right = two_col(self.w, 280)

        lbl(left, "Email", anchor="w").pack(fill="x")
        self.e = entry(left, 28); self.e.pack(fill="x", pady=(2, 8))
        btn(left, "Search", self._load).pack(fill="x")
        divider(left)
        self.info = lbl(left, "", 9, anchor="w"); self.info.pack(fill="x")

        lbl(right, "Reservations", anchor="w").pack(fill="x")
        divider(right)
        fl, self.lb = listbox(right, 16); fl.pack(fill="both", expand=True)

    def _load(self):
        email = self.e.get().strip()
        if not email: return
        try:
            rows = sorted(session.execute("SELECT * FROM reservations_by_customer WHERE customer_email=%s", (email,)),
                          key=lambda r: r.reserved_at, reverse=True)
            self.lb.delete(0, "end")
            if not rows: self.lb.insert("end", "  No reservations found."); self.info.config(text=""); return
            active = sum(1 for r in rows if r.status == 'active')
            self.info.config(text=f"{active} active  ·  {len(rows) - active} cancelled")
            for r in rows:
                mark = "●" if r.status == "active" else "○"
                self.lb.insert("end", f"  {mark}  {r.movie_title:<36}  {r.hall:<6}  Seat {r.seat_number:<3}   {fmt(r.show_time)}")
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

# ── Cancel one ────────────────────────────────────────────────────────────────
class CancelOneWin:
    def __init__(self, p):
        self.w = W(p, 900, 500, "Cancel reservation")
        self.reservations = []
        left, right = two_col(self.w, 280)

        lbl(left, "Email", anchor="w").pack(fill="x")
        self.e = entry(left, 28); self.e.pack(fill="x", pady=(2, 8))
        btn(left, "Load", self._load).pack(fill="x")
        divider(left)
        self.info = lbl(left, "", 9, anchor="w"); self.info.pack(fill="x")

        lbl(right, "Active reservations", anchor="w").pack(fill="x")
        divider(right)
        fl, self.lb = listbox(right, 14); fl.pack(fill="both", expand=True, pady=(0, 8))
        btn(right, "Cancel selected", self._cancel, danger=True).pack(anchor="e")

    def _load(self):
        email = self.e.get().strip()
        if not email: return
        try:
            self.reservations = load_active(email)
            self.lb.delete(0, "end")
            for r in self.reservations: self.lb.insert("end", res_line(r))
            self.info.config(text=f"{len(self.reservations)} active reservation(s)")
            if not self.reservations: messagebox.showinfo("", "No active reservations.", parent=self.w)
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _cancel(self):
        sel = self.lb.curselection()
        if not sel: messagebox.showwarning("", "Select a reservation.", parent=self.w); return
        try:
            do_cancel(self.reservations[sel[0]], self.e.get().strip())
            messagebox.showinfo("Done", "Reservation cancelled.", parent=self.w); self.w.destroy()
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

# ── Cancel many ───────────────────────────────────────────────────────────────
class CancelManyWin:
    def __init__(self, p):
        self.w = W(p, 900, 500, "Cancel multiple")
        self.reservations = []
        left, right = two_col(self.w, 280)

        lbl(left, "Email", anchor="w").pack(fill="x")
        self.e = entry(left, 28); self.e.pack(fill="x", pady=(2, 8))
        btn(left, "Load", self._load).pack(fill="x")
        divider(left)
        self.info = lbl(left, "", 9, anchor="w"); self.info.pack(fill="x")
        divider(left)
        lbl(left, "Ctrl+Click to select multiple", 8, anchor="w").pack(fill="x")
        ghost(left, "Cancel selected", self._sel).pack(fill="x", pady=(4, 2))
        btn(left, "Cancel all", self._all, danger=True).pack(fill="x")

        lbl(right, "Active reservations", anchor="w").pack(fill="x")
        divider(right)
        fl, self.lb = listbox(right, 16, multi=True); fl.pack(fill="both", expand=True)

    def _load(self):
        email = self.e.get().strip()
        if not email: return
        try:
            self.reservations = load_active(email)
            self.lb.delete(0, "end")
            for r in self.reservations: self.lb.insert("end", res_line(r))
            self.info.config(text=f"{len(self.reservations)} active reservation(s)")
            if not self.reservations: messagebox.showinfo("", "No active reservations.", parent=self.w)
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _do(self, chosen):
        try:
            for r in chosen: do_cancel(r, self.e.get().strip())
            messagebox.showinfo("Done", f"Cancelled {len(chosen)} reservation(s).", parent=self.w); self.w.destroy()
        except Exception as e: messagebox.showerror("Error", str(e), parent=self.w)

    def _sel(self):
        sel = self.lb.curselection()
        if not sel: messagebox.showwarning("", "Select at least one.", parent=self.w); return
        self._do([self.reservations[i] for i in sel])

    def _all(self):
        if not self.reservations: messagebox.showwarning("", "Nothing to cancel.", parent=self.w); return
        self._do(self.reservations)

# ── Main ──────────────────────────────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cinema"); self.geometry("280x340"); self.configure(bg=BG); self.resizable(False, False)
        tk.Label(self, text="Cinema", bg=BG, fg=FG, font=("Georgia", 22), anchor="w").pack(fill="x", padx=24, pady=(28, 2))
        tk.Label(self, text="Reservation System", bg=BG, fg=DIM, font=("Georgia", 10), anchor="w").pack(fill="x", padx=24)
        tk.Frame(self, bg="#e0e0dc", height=1).pack(fill="x", pady=12)
        for text, cls in [("Make reservation", MakeWin), ("Update reservation", UpdateWin),
                           ("My reservations", SeeWin), ("Cancel one", CancelOneWin), ("Cancel multiple", CancelManyWin)]:
            ghost(self, text, lambda c=cls: c(self)).pack(fill="x", padx=16, pady=1)
        tk.Frame(self, bg="#e0e0dc", height=1).pack(fill="x", pady=10)
        ghost(self, "Quit", lambda: (cluster.shutdown(), self.destroy())).pack()

if __name__ == '__main__':
    App().mainloop()
