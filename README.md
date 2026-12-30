# Bee-Monitoring-System
Monitors two beehives' entry and exit activity using 8 IR sensors via Arduino Mega. A Python GUI logs and displays real-time in/out detections and saves it to a CSV file.

The recorded files are analyzed with [Bee-Activity-Machine-Learning](https://github.com/vince-tn/Bee-Activity-Machine-Learning). Before gathering data, read the [field guide](FIELD_GUIDE.md).

<img width="683" height="340" alt="Screenshot 2025-07-17 163441" src="https://github.com/user-attachments/assets/8cbd6a1f-b641-4bd8-96cb-43267cdc4ed6" />

[Schematic diagram of the system]

<img width="680" height="340" alt="image" src="https://github.com/user-attachments/assets/ca2ffb97-d4b3-452c-b421-18a22e310571" />

Add the sensors on the reducer or directly on the entrance of the beehive in a non-disruptive manner.

## Setup
1. Upload `BeeSensorConfig.ino` to the Arduino Mega.
2. Install Python 3 with Tkinter, then run:

```
pip install -r requirements.txt
python LogBeeActivity.py
```

## Sensors
Each entrance has an inner and an outer sensor. Inner first is recorded as Out, and outer first is recorded as In. A bee that turns back is not counted.

Bees that follow each other closely are matched in the order they arrived. Bees over the same sensor at the same moment count as one, so a crowded entrance is undercounted. At busy times the direction can be wrong for a minute or so. Use totals over an hour, not single minutes.

| Set | Inner sensor (pin) | Outer sensor (pin) |
| --- | --- | --- |
| Sensors 1-4 | 1 (34) | 3 (30) |
| Sensors 1-4 | 2 (32) | 4 (36) |
| Sensors 5-8 | 5 (24) | 7 (28) |
| Sensors 5-8 | 6 (26) | 8 (22) |

## Logging
1. Enter the port, then the name and species of the hive on each set of sensors.
2. Click **Gather Bee Data**.
3. Check that all four sensor pairs are counting.

If the Arduino is unplugged, the logger keeps trying to reconnect until you click **Stop**.

One CSV file is saved per day, named after the date and the hives, such as `bee_log_20270401_C1_M1.csv`. It has the time, bee type, in or out, sensor, date and hive. An `Online` row is added every minute so an outage is not mistaken for a quiet hive.

## Checking the sensors
```
python CheckSensorAccuracy.py
```

It reports sensor pairs that logged nothing and days where In and Out differ by more than 20%. It can also compare the log with bees counted by hand. Use `manual_counts_template.csv` for the hand counts.

## Sample log
`(sample) bee_log.csv` was made with the first version of the sensor code. That version labelled each sensor In or Out no matter which way the bee was going, so its In and Out columns are not real directions.

<img width="400" height="800" alt="Picture1" src="https://github.com/user-attachments/assets/1b31dcf0-6952-4828-9c57-f5f7e15928a8" />

[System diagram with an off-grid power source]

<img width="300" height="600" alt="Picture2" src="https://github.com/user-attachments/assets/76dc0841-cf8b-4edc-afeb-27863fb2e49a" />

[Algorithm]

## Tests
```
python tests/test_logger.py
```
