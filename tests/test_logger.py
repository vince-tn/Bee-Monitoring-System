import csv
import glob
import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import CheckSensorAccuracy as check
import LogBeeActivity as logger

NOON = datetime(2027, 4, 1, 12, 0, 0)


class FakeSerial:
    script = []

    def __init__(self, port, baud, timeout=None):
        self.is_open = True
        self.lines = list(FakeSerial.script.pop(0)) if FakeSerial.script else []

    def readline(self):
        if not self.lines:
            time.sleep(0.02)
            return b""
        line = self.lines.pop(0)
        if isinstance(line, Exception):
            raise line
        return line

    def close(self):
        self.is_open = False


class FolderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        logger.lane_counts.clear()
        while not logger.messages.empty():
            logger.messages.get()

    def write_csv(self, name, header, rows):
        with open(name, mode="w", newline="") as file:
            csv.writer(file).writerows([header] + rows)
        return name


class LoggerTest(FolderTest):
    def test_lines_from_the_arduino(self):
        self.assertEqual(logger.parse_line("Sensor 7 - Type 2 - In"), ("7", "2", "In"))
        for line in ("noise", "Sensor 3 - Type 1 - Sideways", "Sensor 3 - Type 9 - In", ""):
            self.assertIsNone(logger.parse_line(line))

    def test_reconnects_and_labels_each_hive(self):
        FakeSerial.script = [[b"Sensor 1 - Type 1 - Out\r\n", OSError("unplugged")],
                             [b"\xff noise\r\n", b"Sensor 7 - Type 2 - In\r\n"]]
        logger.serial.Serial = FakeSerial
        logger.RECONNECT_SECONDS = 0.05
        logger.stop_event.clear()
        hives = {"1": {"name": "M3", "species": "Apis Mellifera"}, "2": {"name": "C3", "species": "Apis Cerana"}}
        thread = threading.Thread(target=logger.log_data, args=("COM9", hives))
        thread.start()
        time.sleep(0.6)
        logger.stop_event.set()
        thread.join(3)
        self.assertFalse(thread.is_alive())

        files = glob.glob("bee_log_*_M3_C3.csv")
        self.assertEqual(len(files), 1)
        with open(files[0], newline="") as file:
            rows = list(csv.DictReader(file))
        crossings = [(row["hive"], row["bee type"], row["in or out"], row["sensor"]) for row in rows if row["in or out"] != "Online"]
        self.assertEqual(crossings, [("M3", "2", "Out", "1"), ("C3", "1", "In", "7")])
        self.assertEqual({row["hive"] for row in rows if row["in or out"] == "Online"}, {"M3", "C3"})

    def test_hive_names_are_checked(self):
        hives = logger.default_hives()
        self.assertIsNone(logger.check_hives(hives))
        hives["2"]["name"] = "c1"
        self.assertIn("different names", logger.check_hives(hives))
        hives["2"]["name"] = "M 1/2"
        self.assertIn("letters, numbers", logger.check_hives(hives))

    def test_settings_survive_a_restart_and_a_broken_file(self):
        hives = {"1": {"name": "M2", "species": "Apis Mellifera"}, "2": {"name": "C2", "species": "Apis Cerana"}}
        logger.save_settings("COM7", hives)
        self.assertEqual(logger.load_settings(), {"port": "COM7", "hives": hives})
        with open(logger.SETTINGS_FILE, mode="w") as file:
            file.write("{broken")
        self.assertEqual(logger.load_settings()["port"], logger.DEFAULT_PORT)

    def test_lane_counts_restart_each_day(self):
        logger.count_crossing(NOON, "1")
        logger.count_crossing(NOON, "3")
        self.assertIn("Sensors 1+3: 1 in, 1 out, last 12:00:00", logger.lane_summary())
        logger.count_crossing(datetime(2027, 4, 2, 7, 0, 0), "3")
        self.assertIn("Sensors 1+3: 1 in, 0 out, last 07:00:00", logger.lane_summary())


class SensorCheckTest(FolderTest):
    def logs(self, rows):
        return check.read_logs([self.write_csv("log.csv", logger.HEADER, rows)])

    def test_compares_with_manual_counts(self):
        rows = [[f"08:0{m}:00", 1, "Online", "", "2027-04-01", "C1"] for m in range(10)]
        rows += [[f"08:0{m}:30", 1, "In", 3, "2027-04-01", "C1"] for m in range(9)]
        rows += [["08:10:00", 1, "In", 3, "2027-04-01", "C1"], ["08:05:00", 1, "Out", 1, "2027-04-01", "C1"]]
        manual = self.write_csv("manual.csv", check.MANUAL_COLUMNS, [["2027-04-01", "C1", "8:00", "8:10", 10, 1],
                                                                     ["2027-04-01", "C1", "14:00", "14:10", 5, 5]])
        results = check.compare_counts(self.logs(rows), check.read_manual_counts(manual))
        self.assertEqual((results[0]["logged in"], results[0]["logged out"], results[0]["minutes recorded"]), (9, 1, 10))
        lines = check.accuracy_by_hive(results)
        self.assertEqual(lines[0], "C1: 11 counted by hand, 10 logged, average error 9%")
        self.assertIn("1 manual counts skipped", lines[1])

    def test_finds_dead_lanes_and_lopsided_days(self):
        good = [["08:00:00", 1, d, s, "2027-04-01", "C1"] for d, s in (("In", 3), ("Out", 1), ("In", 4), ("Out", 2))]
        bad = [["08:00:00", 2, "In", 7, "2027-04-01", "M1"]] * 3 + [["08:00:00", 2, "Out", 5, "2027-04-01", "M1"]]
        silent = [["08:00:00", 2, "Online", "", "2027-04-01", "M2"]]
        self.assertEqual(check.find_problems(self.logs(good + bad + silent)),
                         ["2027-04-01 M1: only sensors 5+7 logged bees", "2027-04-01 M1: 3 in but 1 out",
                          "2027-04-01 M2: no bees logged all day"])

    def test_old_logs_are_refused_with_a_reason(self):
        path = self.write_csv("old.csv", ["time", "bee type", "in or out"], [["08:00:00", 1, "In"]])
        with self.assertRaisesRegex(ValueError, "no date, hive, sensor column"):
            check.read_logs([path])


if __name__ == "__main__":
    unittest.main()
