import tkinter as tk
from tkinter import scrolledtext
import serial
import csv
import os
import queue
import threading
from datetime import datetime

DEFAULT_PORT = 'COM5'
BAUD_RATE = 9600
LOG_PREFIX = 'bee_log'
HEADER = ["time", "bee type", "in or out", "sensor", "date"]
MAX_DISPLAY_LINES = 2000

stop_event = threading.Event()
messages = queue.Queue()
worker = None


def log_path(now):
    return f"{LOG_PREFIX}_{now.strftime('%Y%m%d')}.csv"


def write_row(now, bee_type, direction, sensor):
    path = log_path(now)
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, mode='a', newline='') as file:
        writer = csv.writer(file)
        if new_file:
            writer.writerow(HEADER)
        writer.writerow([now.strftime('%H:%M:%S'), bee_type, direction, sensor, now.strftime('%Y-%m-%d')])


def parse_line(line):
    parts = [part.strip() for part in line.split(" - ")]
    if len(parts) != 3 or not parts[0].startswith("Sensor") or not parts[1].startswith("Type"):
        return None
    if parts[2] not in ("In", "Out"):
        return None
    sensor = parts[0].replace("Sensor", "").strip()
    bee_type = parts[1].replace("Type", "").strip()
    return sensor, bee_type, parts[2]


def log_data(port):
    ser = None
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=1)
        messages.put(f"Logging bee activity on {port}...")

        while not stop_event.is_set():
            raw = ser.readline()
            if not raw:
                continue
            line = raw.decode('utf-8', errors='ignore').strip()
            messages.put(f"Received: {line}")

            parsed = parse_line(line)
            if parsed:
                sensor, bee_type, direction = parsed
                now = datetime.now()
                write_row(now, bee_type, direction, sensor)
                messages.put(f"Logged: {now.strftime('%H:%M:%S')}, {bee_type}, {direction}")
    except Exception as e:
        messages.put(f"Error: {str(e)}")
    finally:
        if ser is not None and ser.is_open:
            ser.close()
        messages.put("Logging stopped.")


def start_logging(port_entry):
    global worker
    if worker is not None and worker.is_alive():
        messages.put("Already logging.")
        return
    stop_event.clear()
    worker = threading.Thread(target=log_data, args=(port_entry.get().strip(),), daemon=True)
    worker.start()


def stop_logging_func():
    if worker is None or not worker.is_alive():
        messages.put("Not logging.")
        return
    stop_event.set()


def show_messages(root, log_display):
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

    root.after(100, show_messages, root, log_display)


def gui():
    root = tk.Tk()
    root.title("Bee Activity Log")

    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    root.rowconfigure(1, weight=0)
    root.rowconfigure(2, weight=0)
    root.rowconfigure(3, weight=0)

    log_display = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=("Courier", 10))
    log_display.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

    port_frame = tk.Frame(root)
    port_frame.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
    tk.Label(port_frame, text="Port:").pack(side="left")
    port_entry = tk.Entry(port_frame)
    port_entry.insert(0, DEFAULT_PORT)
    port_entry.pack(side="left", fill="x", expand=True)

    start_button = tk.Button(root, text="Gather Bee Data", command=lambda: start_logging(port_entry))
    stop_button = tk.Button(root, text="Stop", command=stop_logging_func)
    start_button.grid(row=2, column=0, pady=5, sticky="ew")
    stop_button.grid(row=3, column=0, pady=5, sticky="ew")

    root.after(100, show_messages, root, log_display)
    root.mainloop()


if __name__ == "__main__":
    gui()
