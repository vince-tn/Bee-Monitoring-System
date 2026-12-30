const int LANE_COUNT = 4;

const int INNER_SENSOR[LANE_COUNT] = {1, 2, 5, 6};
const int OUTER_SENSOR[LANE_COUNT] = {3, 4, 7, 8};
const int INNER_PIN[LANE_COUNT] = {34, 32, 24, 26};
const int OUTER_PIN[LANE_COUNT] = {30, 36, 28, 22};
const int BEE_TYPE[LANE_COUNT] = {1, 1, 2, 2};

const int SIDE_NONE = 0;
const int SIDE_INNER = 1;
const int SIDE_OUTER = 2;

const unsigned long DEBOUNCE_MS = 30;
const unsigned long REPEAT_MS = 200;
const unsigned long TRANSIT_TIMEOUT_MS = 3000;
const unsigned long LOOP_DELAY_MS = 2;
const int MAX_WAITING = 16;

int innerState[LANE_COUNT];
int outerState[LANE_COUNT];
unsigned long innerChangedAt[LANE_COUNT];
unsigned long outerChangedAt[LANE_COUNT];
unsigned long detectedAt[LANE_COUNT];
int waitingSide[LANE_COUNT];
int waitingCount[LANE_COUNT];
unsigned long waitingSince[LANE_COUNT][MAX_WAITING];

void setup() {
  for (int i = 0; i < LANE_COUNT; i++) {
    pinMode(INNER_PIN[i], INPUT);
    pinMode(OUTER_PIN[i], INPUT);
    innerState[i] = digitalRead(INNER_PIN[i]);
    outerState[i] = digitalRead(OUTER_PIN[i]);
    innerChangedAt[i] = 0;
    outerChangedAt[i] = 0;
    detectedAt[i] = 0;
    waitingSide[i] = SIDE_NONE;
    waitingCount[i] = 0;
  }

  Serial.begin(9600);
}

bool detected(int pin, int &state, unsigned long &changedAt, unsigned long now) {
  int val = digitalRead(pin);
  if (val == state || now - changedAt < DEBOUNCE_MS) {
    return false;
  }
  state = val;
  changedAt = now;
  return val == HIGH;
}

void report(int sensor, int beeType, const char *direction) {
  Serial.print("Sensor ");
  Serial.print(sensor);
  Serial.print(" - Type ");
  Serial.print(beeType);
  Serial.print(" - ");
  Serial.println(direction);
}

void removeOldest(int lane) {
  waitingCount[lane]--;
  for (int i = 0; i < waitingCount[lane]; i++) {
    waitingSince[lane][i] = waitingSince[lane][i + 1];
  }
}

void registerDetection(int lane, int side, unsigned long now) {
  while (waitingCount[lane] > 0 && now - waitingSince[lane][0] > TRANSIT_TIMEOUT_MS) {
    removeOldest(lane);
  }

  if (waitingCount[lane] > 0 && waitingSide[lane] != side) {
    removeOldest(lane);
    if (side == SIDE_OUTER) {
      report(INNER_SENSOR[lane], BEE_TYPE[lane], "Out");
    } else {
      report(OUTER_SENSOR[lane], BEE_TYPE[lane], "In");
    }
    return;
  }

  bool repeated = waitingCount[lane] > 0 && now - detectedAt[lane] < REPEAT_MS;
  detectedAt[lane] = now;
  if (repeated) {
    return;
  }

  if (waitingCount[lane] == MAX_WAITING) {
    removeOldest(lane);
  }
  waitingSide[lane] = side;
  waitingSince[lane][waitingCount[lane]] = now;
  waitingCount[lane]++;
}

void loop() {
  unsigned long now = millis();

  for (int i = 0; i < LANE_COUNT; i++) {
    if (detected(INNER_PIN[i], innerState[i], innerChangedAt[i], now)) {
      registerDetection(i, SIDE_INNER, now);
    }
    if (detected(OUTER_PIN[i], outerState[i], outerChangedAt[i], now)) {
      registerDetection(i, SIDE_OUTER, now);
    }
  }

  delay(LOOP_DELAY_MS);
}
