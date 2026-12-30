import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
import serial
import csv
import json
import os
import queue
import re
import threading
from datetime import datetime

DEFAULT_PORT = 'COM5'
BAUD_RATE = 9600
LOG_PREFIX = 'bee_log'
SETTINGS_FILE = 'bee_log_settings.json'
HEADER = ["time", "bee type", "in or out", "sensor", "date", "hive"]
SPECIES = {"Apis Cerana": 1, "Apis Mellifera": 2}
SENSOR_SETS = {"1": "Sensors 1-4", "2": "Sensors 5-8"}
LANES = {"1+3": ("1", "3"), "2+4": ("2", "4"), "5+7": ("5", "7"), "6+8": ("6", "8")}
ONLINE = "Online"
RECONNECT_SECONDS = 5
MAX_DISPLAY_LINES = 2000

stop_event = threading.Event()
messages = queue.Queue()
worker = None
lane_counts = {}


def default_hives():
    return {"1": {"name": "C1", "species": "Apis Cerana"}, "2": {"name": "M1", "species": "Apis Mellifera"}}


def load_settings():
    settings = {"port": DEFAULT_PORT, "hives": default_hives()}
    try:
        with open(SETTINGS_FILE, encoding='utf-8') as file:
            saved = json.load(file)
        hives = {sensor_set: {"name": str(saved["hives"][sensor_set]["name"]), "species": saved["hives"][sensor_set]["species"]}
                 for sensor_set in SENSOR_SETS}
        if all(hive["species"] in SPECIES for hive in hives.values()):
            settings = {"port": str(saved["port"]), "hives": hives}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return settings


def save_settings(port, hives):
    with open(SETTINGS_FILE, mode='w', encoding='utf-8') as file:
        json.dump({"port": port, "hives": hives}, file, indent=2)


def check_hives(hives):
    names = [hive["name"] for hive in hives.values()]
    if not all(re.fullmatch(r"[A-Za-z0-9-]+", name) for name in names):
        return "Give each hive a name using only letters, numbers and dashes, such as C1 or M1."
    if len({name.lower() for name in names}) < len(names):
        return "The two hives need different names."
    if not all(hive["species"] in SPECIES for hive in hives.values()):
        return "Choose a species for each hive."
    return None


def log_path(now, hives):
    names = "_".join(hives[sensor_set]["name"] for sensor_set in sorted(hives))
    return f"{LOG_PREFIX}_{now.strftime('%Y%m%d')}_{names}.csv"


def write_rows(now, hives, rows):
    path = log_path(now, hives)
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, mode='a', newline='') as file:
        writer = csv.writer(file)
        if new_file:
            writer.writerow(HEADER)
        for sensor_set, direction, sensor in rows:
            hive = hives[sensor_set]
            writer.writerow([now.strftime('%H:%M:%S'), SPECIES[hive["species"]], direction, sensor,
                             now.strftime('%Y-%m-%d'), hive["name"]])


def parse_line(line):
    parts = [part.strip() for part in line.split(" - ")]
    if len(parts) != 3 or not parts[0].startswith("Sensor") or not parts[1].startswith("Type"):
        return None
    sensor = parts[0].replace("Sensor", "").strip()
    sensor_set = parts[1].replace("Type", "").strip()
    if parts[2] not in ("In", "Out") or sensor_set not in SENSOR_SETS:
        return None
    return sensor, sensor_set, parts[2]


def count_crossing(now, sensor):
    day = now.strftime('%Y-%m-%d')
    if lane_counts.get("day") != day:
        lane_counts.clear()
        lane_counts["day"] = day
    lane_counts[sensor] = lane_counts.get(sensor, 0) + 1
    lane_counts["last " + sensor] = now.strftime('%H:%M:%S')


def lane_summary():
    lines = []
    for lane, (inner, outer) in LANES.items():
        last = max(lane_counts.get("last " + inner, ""), lane_counts.get("last " + outer, "")) or "none yet"
        lines.append(f"Sensors {lane}: {lane_counts.get(outer, 0)} in, {lane_counts.get(inner, 0)} out, last {last}")
    return "\n".join(lines)


def read_port(ser, hives):
    last_minute = None
    while not stop_event.is_set():
        now = datetime.now()
        minute = now.strftime('%Y-%m-%d %H:%M')
        if minute != last_minute:
            write_rows(now, hives, [(sensor_set, ONLINE, "") for sensor_set in sorted(hives)])
            last_minute = minute

        raw = ser.readline()
        if not raw:
            continue
        line = raw.decode('utf-8', errors='ignore').strip()
        parsed = parse_line(line)
        if not parsed:
            messages.put(f"Ignored: {line}")
            continue
        sensor, sensor_set, direction = parsed
        now = datetime.now()
        write_rows(now, hives, [(sensor_set, direction, sensor)])
        count_crossing(now, sensor)
        messages.put(f"{now.strftime('%H:%M:%S')}  {hives[sensor_set]['name']}  {direction}  (sensor {sensor})")


def log_data(port, hives):
    while not stop_event.is_set():
        ser = None
        try:
            ser = serial.Serial(port, BAUD_RATE, timeout=1)
            messages.put(f"Logging bee activity on {port}...")
            read_port(ser, hives)
        except Exception as e:
            messages.put(f"Error: {str(e)}")
            messages.put(f"Trying again in {RECONNECT_SECONDS} seconds...")
        finally:
            if ser is not None and ser.is_open:
                ser.close()
        stop_event.wait(RECONNECT_SECONDS)
    messages.put("Logging stopped.")


def is_logging():
    return worker is not None and worker.is_alive()


def start_logging(port, hives):
    global worker
    if is_logging():
        messages.put("Already logging.")
        return
    problem = check_hives(hives)
    if problem:
        messagebox.showerror("Bee Activity Log", problem)
        return
    save_settings(port, hives)
    stop_event.clear()
    worker = threading.Thread(target=log_data, args=(port, hives), daemon=True)
    worker.start()


def stop_logging_func():
    if not is_logging():
        messages.put("Not logging.")
        return
    stop_event.set()


def show_messages(root, log_display, lane_var, inputs):
    received = False
    while True:
        try:
            message = messages.get_nowait()
        except queue.Empty:
            break
        log_display.insert(tk.END, message + "\n")
        received = True

    if received:
        line_count = int(log_display.index('end-1c').split('.')[0])
        if line_count > MAX_DISPLAY_LINES:
            log_display.delete('1.0', f'{line_count - MAX_DISPLAY_LINES}.0')
        log_display.see(tk.END)

    lane_var.set(lane_summary())
    for widget in inputs:
        editable = 'readonly' if isinstance(widget, ttk.Combobox) else 'normal'
        state = 'disabled' if is_logging() else editable
        if str(widget.cget('state')) != state:
            widget.configure(state=state)

    root.after(100, show_messages, root, log_display, lane_var, inputs)


def gui():
    settings = load_settings()

    root = tk.Tk()
    root.title("Bee Activity Log")

    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)

    log_display = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=("Courier", 10))
    log_display.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

    lane_var = tk.StringVar(value=lane_summary())
    tk.Label(root, textvariable=lane_var, font=("Courier", 10), justify="left").grid(row=1, column=0, padx=10, sticky="w")

    form = tk.Frame(root)
    form.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
    form.columnconfigure(1, weight=1)
    form.columnconfigure(2, weight=1)

    tk.Label(form, text="Port:").grid(row=0, column=0, sticky="w")
    port_entry = tk.Entry(form)
    port_entry.insert(0, settings["port"])
    port_entry.grid(row=0, column=1, columnspan=2, pady=2, sticky="ew")

    inputs = [port_entry]
    fields = {}
    for row, (sensor_set, label) in enumerate(SENSOR_SETS.items(), start=1):
        tk.Label(form, text=label + ":").grid(row=row, column=0, sticky="w")
        name_entry = tk.Entry(form)
        name_entry.insert(0, settings["hives"][sensor_set]["name"])
        name_entry.grid(row=row, column=1, padx=(0, 5), pady=2, sticky="ew")
        species_box = ttk.Combobox(form, values=list(SPECIES), state='readonly')
        species_box.set(settings["hives"][sensor_set]["species"])
        species_box.grid(row=row, column=2, pady=2, sticky="ew")
        fields[sensor_set] = (name_entry, species_box)
        inputs += [name_entry, species_box]

    def start():
        hives = {sensor_set: {"name": name.get().strip(), "species": species.get()}
                 for sensor_set, (name, species) in fields.items()}
        start_logging(port_entry.get().strip(), hives)

    def close():
        if is_logging() and not messagebox.askyesno("Bee Activity Log", "Logging is still running. Stop it and close?"):
            return
        stop_event.set()
        if worker is not None:
            worker.join(timeout=3)
        root.destroy()

    tk.Button(root, text="Gather Bee Data", command=start).grid(row=3, column=0, pady=5, sticky="ew")
    tk.Button(root, text="Stop", command=stop_logging_func).grid(row=4, column=0, pady=5, sticky="ew")
    root.protocol("WM_DELETE_WINDOW", close)

    root.after(100, show_messages, root, log_display, lane_var, inputs)
    root.mainloop()


if __name__ == "__main__":
    gui()
