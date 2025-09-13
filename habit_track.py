import requests
import customtkinter as ctk
from tkinter import ttk, messagebox
import mysql.connector
import time
import pync
import threading
import bcrypt
from google_auth_oauthlib.flow import InstalledAppFlow



# ------------------ Global Theme Setup ------------------
ctk.set_appearance_mode("dark")           # start in dark mode
ctk.set_default_color_theme("green")      # hacker green palette

APP_FONT_TITLE = ("Consolas", 22, "bold")
APP_FONT_SUBTITLE = ("Consolas", 16, "bold")
APP_FONT_TEXT = ("Consolas", 13)

# ------------------ MySQL Connection ------------------

def connect_db():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Prateek@068",    # <-- your MySQL password
            database="habit_tracker"   # <-- make sure this schema exists
        )
        return conn
    except mysql.connector.Error as err:
        messagebox.showerror("Database Error", f"Error: {err}")
        return None

# ------------------ Google Login ------------------
def google_login():
    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            "client_secret.json",
            scopes=[
                "openid",
                "https://www.googleapis.com/auth/userinfo.email",
                "https://www.googleapis.com/auth/userinfo.profile",
            ],
        )

        creds = flow.run_local_server(port=0)

        response = requests.get(
            "https://www.googleapis.com/oauth2/v1/userinfo",
            params={"alt": "json"},
            headers={"Authorization": f"Bearer {creds.token}"},
        )
        user_info = response.json()
        email = user_info["email"]

        conn = connect_db()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE username=%s", (email,))
            user = cursor.fetchone()

            if not user:
                # Register new Google user (no password, XP = 0)
                cursor.execute(
                    "INSERT INTO users (username, password, xp) VALUES (%s, %s, %s)",
                    (email, "", 0),
                )
                conn.commit()

            conn.close()

        open_dashboard(email)

    except Exception as e:
        messagebox.showerror("Google Login Failed", str(e))

# ------------------ Notification System ------------------
def schedule_notifications():
    def send_notification():
        pync.notify(
            "⏰ Reminder: Don’t forget to log your habits today! 💪",
            title="Habit Tracker",
        )
        # Repeat every 1 hour
        threading.Timer(3600, send_notification).start()

    send_notification()

# ------------------ Clock Function ------------------
def update_clock():
    current_time = time.strftime("%I:%M:%S %p")
    clock_label.configure(text=current_time)
    clock_label.after(1000, update_clock)

# ------------------ Add Habit ------------------
def add_habit(username):
    def save_habit():
        habit = entry_habit.get()
        if habit.strip() == "":
            messagebox.showwarning("Input Error", "Habit cannot be empty!")
            return

        conn = connect_db()
        if conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO habits (username, habit_name, status) VALUES (%s, %s, %s)",
                (username, habit, "Pending"),
            )
            conn.commit()
            conn.close()
            messagebox.showinfo("Success", f"Habit '{habit}' added!")
            add_window.destroy()

    add_window = ctk.CTkToplevel()
    add_window.title("Add Habit")
    add_window.geometry("360x200")

    ctk.CTkLabel(add_window, text="Enter Habit", font=APP_FONT_SUBTITLE, text_color="lime").pack(pady=10)
    entry_habit = ctk.CTkEntry(add_window, width=280, placeholder_text="e.g., Read 20 minutes")
    entry_habit.pack(pady=10)
    ctk.CTkButton(add_window, text="Save", command=save_habit, fg_color="lime", text_color="black", hover_color="green").pack(pady=10)

# ------------------ Mark Habit Done + Reward XP ------------------
def mark_habit_done(username):
    conn = connect_db()
    if conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, habit_name, status FROM habits WHERE username=%s", (username,)
        )
        habits = cursor.fetchall()
        conn.close()

        if not habits:
            messagebox.showinfo("No Habits", "No habits found!")
            return

        def update_status():
            selected = habit_listbox.curselection()
            if selected:
                habit_id = habits[selected[0]][0]
                conn2 = connect_db()
                cursor2 = conn2.cursor()

                # Update habit status
                cursor2.execute("UPDATE habits SET status=%s WHERE id=%s", ("Done", habit_id))

                # Reward XP (+10 per habit)
                cursor2.execute("UPDATE users SET xp = xp + 10 WHERE username=%s", (username,))
                conn2.commit()
                conn2.close()

                messagebox.showinfo("Reward 🎉", "Habit marked as Done! You earned +10 XP")
                update_xp_label(username)
                done_window.destroy()

        done_window = ctk.CTkToplevel()
        done_window.title("Mark Habit Done")
        done_window.geometry("360x320")

        ctk.CTkLabel(done_window, text="Select Habit", font=APP_FONT_SUBTITLE, text_color="lime").pack(pady=10)

        # Using a standard Listbox for quick selection
        list_frame = ctk.CTkFrame(done_window)
        list_frame.pack(pady=5, padx=12, fill="both", expand=True)
        habit_listbox = ctk.CTkScrollableFrame(list_frame, height=180)
        habit_listbox.pack(fill="both", expand=True)

        # Fake "listbox" using labels inside a scrollable frame for dark-theme friendliness
        # Keep a simple selection mechanism:
        selected_index = {"idx": None}
        labels = []

        def make_select_closure(i):
            def _on_click():
                # clear previous highlight
                for lab in labels:
                    lab.configure(fg_color="transparent")
                labels[i].configure(fg_color="#163816")
                selected_index["idx"] = i
            return _on_click

        for idx, h in enumerate(habits):
            lab = ctk.CTkButton(habit_listbox, text=f"{h[1]} ({h[2]})", width=280,
                                fg_color="transparent", hover_color="#143114",
                                command=make_select_closure(idx))
            lab.pack(pady=4, padx=6)
            labels.append(lab)

        def _mark_done():
            if selected_index["idx"] is None:
                messagebox.showwarning("Select", "Please select a habit first.")
                return
            # mimic listbox.curselection()
            nonlocal habits
            class FauxListbox:
                def curselection(self):
                    return (selected_index["idx"],)
            nonlocal habit_listbox
            habit_listbox = FauxListbox()
            update_status()

        ctk.CTkButton(done_window, text="Mark Done", command=_mark_done, fg_color="lime", text_color="black", hover_color="green").pack(pady=10)

# ------------------ View Progress ------------------
def view_progress(username):
    conn = connect_db()
    if conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT habit_name, status FROM habits WHERE username=%s", (username,)
        )
        habits = cursor.fetchall()
        conn.close()

        progress_window = ctk.CTkToplevel()
        progress_window.title("Progress")
        progress_window.geometry("520x360")

        ctk.CTkLabel(progress_window, text="Your Habits", font=APP_FONT_SUBTITLE, text_color="lime").pack(pady=8)

        tree_frame = ctk.CTkFrame(progress_window)
        tree_frame.pack(fill="both", expand=True, padx=12, pady=8)

        # ttk.Treeview works fine; appearance won't fully match dark theme but it's okay
        columns = ("Habit", "Status")
        tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=12)
        tree.heading("Habit", text="Habit")
        tree.heading("Status", text="Status")
        tree.column("Habit", width=280)
        tree.column("Status", width=120)
        tree.pack(fill="both", expand=True)

        for h in habits:
            tree.insert("", "end", values=h)

# ------------------ Update XP Label ------------------
def update_xp_label(username):
    conn = connect_db()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT xp FROM users WHERE username=%s", (username,))
        row = cursor.fetchone()
        conn.close()

        xp = row[0] if row else 0
        level = xp // 100  # Level up every 100 XP
        xp_label.configure(text=f"⭐ XP: {xp}  |  🏆 Level: {level}")

        # Optional visual: progress to next level
        next_level_base = (level + 0) * 100
        into_level = xp - next_level_base
        pct = (into_level / 100.0) if into_level >= 0 else 0
        try:
            xp_progress.set(min(max(pct, 0), 1))
        except:
            pass

# ------------------ Register Function ------------------
def register_user():
    def save_user():
        username = entry_reg_username.get().strip()
        password = entry_reg_password.get().strip()

        if username == "" or password == "":
            messagebox.showwarning("Input Error", "All fields are required!")
            return

        conn = connect_db()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
            existing_user = cursor.fetchone()

            if existing_user:
                messagebox.showerror("Error", "Username already exists!")
                conn.close()
                return

            # Hash password
            hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

            cursor.execute(
                "INSERT INTO users (username, password, xp) VALUES (%s, %s, %s)",
                (username, hashed_pw, 0),
            )
            conn.commit()
            conn.close()
            messagebox.showinfo("Success", "Registration Successful! You can now login.")
            reg_window.destroy()

    reg_window = ctk.CTkToplevel()
    reg_window.title("Register")
    reg_window.geometry("420x300")

    ctk.CTkLabel(reg_window, text="📝 Register", font=APP_FONT_SUBTITLE, text_color="lime").pack(pady=12)

    form = ctk.CTkFrame(reg_window, corner_radius=12)
    form.pack(padx=16, pady=8, fill="x")

    ctk.CTkLabel(form, text="Username", font=APP_FONT_TEXT).pack(pady=6)
    entry_reg_username = ctk.CTkEntry(form, width=300, placeholder_text="Enter username")
    entry_reg_username.pack(pady=6)

    ctk.CTkLabel(form, text="Password", font=APP_FONT_TEXT).pack(pady=6)
    entry_reg_password = ctk.CTkEntry(form, width=300, placeholder_text="Enter password", show="*")
    entry_reg_password.pack(pady=6)

    ctk.CTkButton(form, text="Register", command=save_user, fg_color="lime", text_color="black", hover_color="green", width=240).pack(pady=12)

# ------------------ Login Function ------------------
def login_user():
    username = entry_username.get().strip()
    password = entry_password.get().strip()

    if username == "" or password == "":
        messagebox.showwarning("Input Error", "Please fill all fields!")
        return

    conn = connect_db()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM users WHERE username=%s", (username,))
        result = cursor.fetchone()
        conn.close()

        if result:
            stored_hash = result[0].encode("utf-8") if isinstance(result[0], str) else result[0]
            if stored_hash and bcrypt.checkpw(password.encode("utf-8"), stored_hash):
                open_dashboard(username)
            else:
                messagebox.showerror("Login Failed", "Invalid username or password")
        else:
            messagebox.showerror("Login Failed", "Invalid username or password")

# ------------------ Theme Toggle ------------------
def switch_theme(button_widget):
    current = ctk.get_appearance_mode()
    if current == "Dark":
        ctk.set_appearance_mode("light")
        button_widget.configure(text="Switch to Dark Mode")
    else:
        ctk.set_appearance_mode("dark")
        button_widget.configure(text="Switch to Light Mode")

# ------------------ Dashboard ------------------
def open_dashboard(username):
    # Destroy login window
    try:
        login_window.destroy()
    except:
        pass

    dashboard = ctk.CTk()
    dashboard.title("Habit Tracker Dashboard")
    dashboard.geometry("940x600")   # slightly bigger to fit reminders

    # Header
    header = ctk.CTkFrame(dashboard, corner_radius=12)
    header.pack(fill="x", padx=16, pady=10)

    title = ctk.CTkLabel(header, text=f"Welcome {username} 👋", font=APP_FONT_TITLE, text_color="lime")
    title.pack(side="left", padx=12, pady=10)

    theme_btn = ctk.CTkButton(header, text="Switch to Light Mode",
                              command=lambda: switch_theme(theme_btn),
                              fg_color="gray20", hover_color="gray35")
    theme_btn.pack(side="right", padx=12, pady=10)

    # Clock & XP row
    row = ctk.CTkFrame(dashboard, corner_radius=12)
    row.pack(fill="x", padx=16, pady=10)

    global clock_label
    clock_card = ctk.CTkFrame(row, corner_radius=12)
    clock_card.pack(side="left", expand=True, fill="x", padx=8, pady=8)
    ctk.CTkLabel(clock_card, text="🕒 Current Time", font=APP_FONT_TEXT).pack(pady=(10, 2))
    clock_label = ctk.CTkLabel(clock_card, text="", font=("Consolas", 20, "bold"), text_color="cyan")
    clock_label.pack(pady=(0, 12))
    update_clock()

    xp_card = ctk.CTkFrame(row, corner_radius=12)
    xp_card.pack(side="left", expand=True, fill="x", padx=8, pady=8)
    ctk.CTkLabel(xp_card, text="⭐ XP & Level", font=APP_FONT_TEXT).pack(pady=(10, 2))

    global xp_label, xp_progress
    xp_label = ctk.CTkLabel(xp_card, text="⭐ XP: 0 | 🏆 Level: 0", font=("Consolas", 16, "bold"), text_color="gold")
    xp_label.pack(pady=6)
    xp_progress = ctk.DoubleVar(value=0.0)
    bar = ctk.CTkProgressBar(xp_card, variable=xp_progress)
    bar.pack(pady=(0, 12), padx=20, fill="x")

    update_xp_label(username)

    # Actions row
    actions = ctk.CTkFrame(dashboard, corner_radius=12)
    actions.pack(fill="x", padx=16, pady=10)

    ctk.CTkButton(actions, text="➕ Add Habit", width=220,
                  command=lambda: add_habit(username),
                  fg_color="lime", text_color="black", hover_color="green").pack(side="left", padx=8, pady=10)

    ctk.CTkButton(actions, text="📊 View Progress", width=220,
                  command=lambda: view_progress(username)).pack(side="left", padx=8, pady=10)

    ctk.CTkButton(actions, text="✅ Mark Habit Done", width=220,
                  command=lambda: mark_habit_done(username)).pack(side="left", padx=8, pady=10)

    ctk.CTkButton(actions, text="🚪 Logout", width=220,
                  command=dashboard.destroy, fg_color="#3a0000", hover_color="#5a0000").pack(side="left", padx=8, pady=10)

    # === NEW: Upcoming Habits / Reminders Section ===
    reminders_frame = ctk.CTkFrame(dashboard, corner_radius=12)
    reminders_frame.pack(fill="both", expand=True, padx=16, pady=10)

    ctk.CTkLabel(reminders_frame, text="📅 Upcoming Habits (Today & Tomorrow)", 
                 font=APP_FONT_SUBTITLE, text_color="lime").pack(pady=8)

    scroll = ctk.CTkScrollableFrame(reminders_frame, width=880, height=200)
    scroll.pack(fill="both", expand=True, padx=12, pady=8)

    # Fetch habits
    conn = connect_db()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT habit_name, status FROM habits WHERE username=%s", (username,))
        habits = cursor.fetchall()
        conn.close()

        if habits:
            for habit_name, status in habits:
                symbol = "✔️" if status == "Done" else "❌"
                item = ctk.CTkLabel(scroll, text=f"{symbol} {habit_name}", 
                                    font=APP_FONT_TEXT, anchor="w", text_color="white")
                item.pack(fill="x", padx=6, pady=4)
        else:
            ctk.CTkLabel(scroll, text="No habits found. Add some to get started!",
                         font=APP_FONT_TEXT, text_color="gray").pack(pady=20)

    # Start automatic notifications
    schedule_notifications()

    dashboard.mainloop()


# ------------------ Login Window ------------------
login_window = ctk.CTk()
login_window.title("Login - Habit Tracker")
login_window.geometry("480x440")

# Title
title = ctk.CTkLabel(login_window, text="⚡  Habit Tracker ⚡", font=APP_FONT_TITLE, text_color="lime")
title.pack(pady=14)

# Card
card = ctk.CTkFrame(login_window, corner_radius=16)
card.pack(padx=20, pady=10, fill="both", expand=True)

ctk.CTkLabel(card, text="Login", font=APP_FONT_SUBTITLE).pack(pady=(18, 8))

entry_username = ctk.CTkEntry(card, width=320, placeholder_text="Username")
entry_username.pack(pady=8)

entry_password = ctk.CTkEntry(card, width=320, placeholder_text="Password", show="*")
entry_password.pack(pady=8)

ctk.CTkButton(card, text="Login", command=login_user,
              fg_color="lime", text_color="black", hover_color="green", width=260).pack(pady=12)

ctk.CTkButton(card, text="Register", command=register_user, width=260).pack(pady=6)

ctk.CTkButton(card, text="Login with Google", command=google_login, width=260).pack(pady=6)

# Theme toggle on login
login_theme_btn = ctk.CTkButton(login_window, text="Switch to Light Mode",
                                command=lambda: switch_theme(login_theme_btn),
                                fg_color="gray20", hover_color="gray35")
login_theme_btn.pack(pady=12)

login_window.mainloop()
