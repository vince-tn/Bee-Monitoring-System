import csv
import os
import tkinter as tk
from collections import defaultdict
from datetime import datetime
from tkinter import filedialog, messagebox

LANES = {"1": "1+3", "3": "1+3", "2": "2+4", "4": "2+4", "5": "5+7", "7": "5+7", "6": "6+8", "8": "6+8"}
MAX_IN_OUT_DIFFERENCE = 0.2
MANUAL_COLUMNS = ["date", "hive", "start", "end", "in", "out"]
RESULT_COLUMNS = ["date", "hive", "start", "end", "manual in", "logged in", "manual out", "logged out", "minutes recorded"]


def parse_time(value):
    value = value.strip()
    return datetime.strptime(value, "%H:%M:%S" if value.count(":") == 2 else "%H:%M").time()


def read_logs(files):
    rows = []
    for path in files:
        with open(path, newline='', encoding='utf-8-sig') as file:
            reader = csv.DictReader(file)
            missing = {"time", "in or out", "sensor", "date", "hive"} - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{os.path.basename(path)} has no {', '.join(sorted(missing))} column. "
                                 "Use files made by the current logger.")
            for row in reader:
                rows.append({"date": row["date"], "hive": row["hive"], "time": parse_time(row["time"]),
                             "direction": row["in or out"].strip(), "sensor": row["sensor"].strip()})
    return rows


def read_manual_counts(path):
    with open(path, newline='', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        missing = set(MANUAL_COLUMNS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"The manual count file has no {', '.join(sorted(missing))} column.")
        counts = []
        for row in reader:
            start, end = parse_time(row["start"]), parse_time(row["end"])
            if end <= start:
                raise ValueError(f"The end time must be after the start time: {row['date']} {row['start']}-{row['end']}.")
            counts.append({"date": row["date"].strip(), "hive": row["hive"].strip(), "start": start, "end": end,
                           "in": int(row["in"]), "out": int(row["out"])})
    if not counts:
        raise ValueError("The manual count file is empty.")
    return counts


def compare_counts(logs, manual):
    results = []
    for count in manual:
        window = [row for row in logs if row["date"] == count["date"] and row["hive"] == count["hive"]
                  and count["start"] <= row["time"] < count["end"]]
        results.append({
            "date": count["date"], "hive": count["hive"],
            "start": count["start"].strftime("%H:%M"), "end": count["end"].strftime("%H:%M"),
            "manual in": count["in"], "logged in": sum(row["direction"] == "In" for row in window),
            "manual out": count["out"], "logged out": sum(row["direction"] == "Out" for row in window),
            "minutes recorded": len({(row["time"].hour, row["time"].minute) for row in window}),
        })
    return results


def accuracy_by_hive(results):
    lines = []
    for hive in sorted({row["hive"] for row in results}):
        rows = [row for row in results if row["hive"] == hive and row["minutes recorded"] > 0]
        skipped = sum(row["hive"] == hive for row in results) - len(rows)
        manual = sum(row["manual in"] + row["manual out"] for row in rows)
        if manual == 0:
            lines.append(f"{hive}: nothing to compare")
        else:
            logged = sum(row["logged in"] + row["logged out"] for row in rows)
            error = sum(abs(row["logged in"] - row["manual in"]) + abs(row["logged out"] - row["manual out"]) for row in rows)
            lines.append(f"{hive}: {manual} counted by hand, {logged} logged, average error {error / manual:.0%}")
        if skipped:
            lines.append(f"{hive}: {skipped} manual counts skipped, nothing was recorded then")
    return lines


def find_problems(logs):
    totals = defaultdict(lambda: {"In": 0, "Out": 0})
    lanes = defaultdict(set)
    hive_lanes = defaultdict(set)
    for row in logs:
        if row["direction"] not in ("In", "Out"):
            continue
        key = (row["date"], row["hive"])
        totals[key][row["direction"]] += 1
        lane = LANES.get(row["sensor"])
        if lane:
            lanes[key].add(lane)
            hive_lanes[row["hive"]].add("1-4" if lane in ("1+3", "2+4") else "5-8")

    problems = []
    for date, hive in sorted({(row["date"], row["hive"]) for row in logs}):
        total = totals[(date, hive)]
        if total["In"] + total["Out"] == 0:
            problems.append(f"{date} {hive}: no bees logged all day")
            continue
        if len(lanes[(date, hive)]) == 1:
            problems.append(f"{date} {hive}: only sensors {next(iter(lanes[(date, hive)]))} logged bees")
        difference = abs(total["In"] - total["Out"]) / max(total["In"], total["Out"])
        if difference > MAX_IN_OUT_DIFFERENCE:
            problems.append(f"{date} {hive}: {total['In']} in but {total['Out']} out")
    return problems


def save_results(path, results):
    with open(path, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(results)


def main():
    root = tk.Tk()
    root.withdraw()
    try:
        log_files = filedialog.askopenfilenames(title="Select bee_log files", filetypes=[("CSV files", "*.csv")])
        if not log_files:
            return
        logs = read_logs(log_files)
        problems = find_problems(logs)
        report = "Daily check:\n" + ("\n".join(problems) if problems else "No problems found.")

        if messagebox.askyesno("Sensor Check", report + "\n\nCompare with a manual count file?"):
            manual_file = filedialog.askopenfilename(title="Select the manual count file", filetypes=[("CSV files", "*.csv")])
            if manual_file:
                results = compare_counts(logs, read_manual_counts(manual_file))
                output = os.path.join(os.path.dirname(manual_file), "sensor_accuracy.csv")
                save_results(output, results)
                messagebox.showinfo("Sensor Check", "\n".join(accuracy_by_hive(results)) + f"\n\nSaved at:\n{output}")
    except Exception as e:
        messagebox.showerror("Sensor Check Error", str(e))
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
