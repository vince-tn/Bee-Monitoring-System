# Field guide
How to gather data that can show whether Apis cerana and Apis mellifera have different daily activity patterns.

## 1. Hives
**Record at least 4 hives of each species, from different colonies.** This matters more than the number of days. Any two hives differ, so one hive per species can't separate a species difference from a hive difference.

| Hives per species | Lowest possible p-value | Can it show a species difference? |
| --- | --- | --- |
| 1 | None | No |
| 2 | 0.33 | No |
| 3 | 0.10 | No |
| 4 | 0.03 | Yes, if the difference is clear |
| 5 | 0.01 | Yes, with more room for noise |

If only one or two hives per species are available, the data can still show that those hives differ. The write-up should say hives, not species.

## 2. Schedule
Always record one cerana hive and one mellifera hive at the same time on the same unit. Both then get the same weather, flowers and days.

**Swap the two sets of sensors halfway through each pair.** Otherwise, a difference between the sensors could look like a difference between the species.

| Days | Sensors 1-4 | Sensors 5-8 |
| --- | --- | --- |
| 1-4 | C1 | M1 |
| 5-8 | M1 | C1 |
| 9-12 | C2 | M2 |
| 13-16 | M2 | C2 |
| 17-20 | C3 | M3 |
| 21-24 | M3 | C3 |
| 25-28 | C4 | M4 |
| 29-32 | M4 | C4 |

One unit needs 32 days. Two units need 16. When the sensors move, change the hive names and species in the logger.

## 3. Before starting
- [ ] Get permission and ask the beekeepers to avoid opening the hives between 6:00 and 18:00.
- [ ] Write down each hive's name, species, location and number of frames covered with bees.
- [ ] Decide which model is the main one and write it down. Choosing after seeing the scores makes the result look better than it is.
- [ ] Turn off sleep and automatic updates on the laptop and set its clock.
- [ ] Do one full trial day and run it through both programs.

## 4. Check the sensors by hand
Do this on the first day of every row in the schedule.

1. Film each entrance for 10 minutes in the morning, at noon and in the afternoon. Include the busiest time of the day.
2. Count the bees going in and out from the video.
3. Enter the counts in a copy of `manual_counts_template.csv`.
4. Run `CheckSensorAccuracy.py`.

Report the error for each hive. Compare the two species as well: if the sensors miss more bees of one species, fix that before continuing.

Compare quiet and busy times too. Bees that pass a sensor together count as one, so a busy hive can lose more bees at its peak and its daily pattern will look flatter than it is. If the busy videos are much further off than the quiet ones, narrow each lane so bees pass one at a time.

## 5. Every day
- [ ] Start logging before 6:00 and stop after 18:00. Days with less than 10 recorded hours are not used for training.
- [ ] Check that all four sensor pairs are counting.
- [ ] Note the rain, temperature and anything unusual.
- [ ] Run `CheckSensorAccuracy.py` on the day's file.
- [ ] **Copy the file to Google Drive and to a USB drive that same evening.**

Never edit the original files. Don't remove a day because its results look odd. If a day has to be left out, write down why before looking at the scores.

## 6. Reading the results
| Result | What it means |
| --- | --- |
| p below 0.05 and most hives identified correctly | The species' daily patterns differ, at this place and season |
| p below 0.05 but few hives identified correctly | The patterns differ on average, but not enough to identify a single hive |
| p of 0.05 or higher | No difference was shown. There may be none, or too few hives to see it |

All three are valid findings. Report the result you get, along with the number of hives.
