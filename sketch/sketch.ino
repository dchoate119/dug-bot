// dug-bot: drive motors, MG995 servo and MPU-6050 IMU.
//
// Python calls over the Bridge:
//   drive(left, right)  speeds -255..255; motors stop if no call for WATCHDOG_MS
//   servo(angle)        0..180; pulses for 0.8 s, then stops sending
//   imu_check()         "found, whoami=0x.." or "not found at 0x68"
//   imu_read()          "ax,ay,az,gx,gy,gz" in g and deg/s, "" if not found
//   yaw()               heading in degrees since startup, left (CCW) is +, not wrapped
//   led_text(text)      scroll text once across the 8x13 LED matrix (returns at once)
//
// Wiring:
//   Motor driver  M1A D5, M1B D6 (left), M2A D3, M2B D10 (right)
//   MG995 servo   signal D9, 5V
//   MPU-6050      SDA D20, SCL D21, 3.3V, address 0x68
//
// Driver logic per motor: A=PWM,B=0 forward; A=0,B=PWM reverse; both 0 coast.
// Code copied from sumo-wrestler (motors, IMU) and impenetrable-safe (servo).

#include <Wire.h>
#include <ArduinoGraphics.h>  // before the matrix library, so it gets text support
#include <Arduino_LED_Matrix.h>
#include "Arduino_RouterBridge.h"

// ---------- motors ----------
const int M1A = 5;
const int M1B = 6;
const int M2A = 3;
const int M2B = 10;

// Flip if a motor spins the wrong way for a positive speed
const bool INVERT_M1 = true;
const bool INVERT_M2 = true;

const unsigned long WATCHDOG_MS = 200;

unsigned long last_cmd_ms = 0;
bool stopped = true;

void set_motor(int pin_a, int pin_b, int speed, bool invert) {
    speed = constrain(speed, -255, 255);
    if (invert) speed = -speed;
    // analogWrite only (no digitalWrite) so the pins stay in PWM mode
    analogWrite(pin_a, speed > 0 ? speed : 0);
    analogWrite(pin_b, speed < 0 ? -speed : 0);
}

void stop_motors() {
    set_motor(M1A, M1B, 0, false);
    set_motor(M2A, M2B, 0, false);
    stopped = true;
}

// Exposed to Python: left -> motor 1, right -> motor 2
void drive(int left, int right) {
    set_motor(M1A, M1B, left, INVERT_M1);
    set_motor(M2A, M2B, right, INVERT_M2);
    last_cmd_ms = millis();
    stopped = (left == 0 && right == 0);
}

// ---------- servo ----------
const int SERVO_PIN = 9;
const int MOVE_PULSES = 40;  // 40 x 20 ms = 0.8 s of signal, then stop

int target_us = 1500;
int pulses_left = 0;

// Exposed to Python: angle 0-180
void servo(int angle) {
    angle = constrain(angle, 0, 180);
    target_us = map(angle, 0, 180, 500, 2500);
    pulses_left = MOVE_PULSES;
}

// ---------- IMU ----------
const uint8_t IMU_ADDR = 0x68;
const uint8_t REG_GYRO_CONFIG = 0x1B;
const uint8_t REG_ACCEL_CONFIG = 0x1C;
const uint8_t REG_ACCEL_XOUT_H = 0x3B;
const uint8_t REG_PWR_MGMT_1 = 0x6B;
const uint8_t REG_WHO_AM_I = 0x75;

const uint8_t RANGE_MAX = 0x18;     // ±16 g / ±2000 deg/s in the config registers
const float ACCEL_LSB = 2048.0;     // counts per g at ±16 g
const float GYRO_LSB = 16.4;        // counts per deg/s at ±2000 deg/s

bool imu_found = false;

void write_reg(uint8_t reg, uint8_t val) {
    Wire.beginTransmission(IMU_ADDR);
    Wire.write(reg);
    Wire.write(val);
    Wire.endTransmission();
}

// Point at reg, then request n bytes
void request(uint8_t reg, uint8_t n) {
    Wire.beginTransmission(IMU_ADDR);
    Wire.write(reg);
    Wire.endTransmission(false);
    Wire.requestFrom(IMU_ADDR, n);
}

String imu_check() {
    if (!imu_found) return "not found at 0x68";
    request(REG_WHO_AM_I, 1);
    return "found, whoami=0x" + String(Wire.read(), HEX);
}

String imu_read() {
    if (!imu_found) return "";
    request(REG_ACCEL_XOUT_H, 14);
    int16_t v[7];  // ax, ay, az, temp, gx, gy, gz
    for (int i = 0; i < 7; i++) {
        uint8_t hi = Wire.read();
        uint8_t lo = Wire.read();
        v[i] = (int16_t)((hi << 8) | lo);
    }
    String s;
    for (int i = 0; i < 3; i++) s += String(v[i] / ACCEL_LSB, 3) + ",";
    for (int i = 4; i < 7; i++) s += String(v[i] / GYRO_LSB, 1) + (i < 6 ? "," : "");
    return s;
}

// ---------- yaw: integrate gyro z ----------
const uint8_t REG_GYRO_ZOUT_H = 0x47;
const unsigned long YAW_PERIOD_US = 5000;  // sample at 200 Hz
const int BIAS_SAMPLES = 200;              // 1 s at startup; keep the robot still

float gz_bias = 0;  // deg/s the gyro reads while still
float yaw_deg = 0;
unsigned long last_yaw_us = 0;

float read_gz() {
    request(REG_GYRO_ZOUT_H, 2);
    uint8_t hi = Wire.read();
    uint8_t lo = Wire.read();
    return (int16_t)((hi << 8) | lo) / GYRO_LSB;
}

void calibrate_gz() {
    float sum = 0;
    for (int i = 0; i < BIAS_SAMPLES; i++) {
        sum += read_gz();
        delayMicroseconds(YAW_PERIOD_US);
    }
    gz_bias = sum / BIAS_SAMPLES;
}

void update_yaw() {
    unsigned long now = micros();
    if (now - last_yaw_us < YAW_PERIOD_US) return;
    float dt = (now - last_yaw_us) / 1e6;  // real gap, so slow loops (servo pulses) still add up right
    last_yaw_us = now;
    yaw_deg += (read_gz() - gz_bias) * dt;
}

// Exposed to Python
float yaw() {
    return yaw_deg;
}

// ---------- LED matrix text ----------
// Scrolls one column per step from loop(). The library's own scroll blocks the
// loop for the whole message, which would stall yaw, the watchdog and the servo.
const unsigned long SCROLL_MS = 70;  // per column

Arduino_LED_Matrix matrix;
String scroll_text = "";
int scroll_x = 0;         // left edge of the text; starts off the right side
int scroll_end = 0;       // stop when scroll_x reaches this
unsigned long last_scroll_ms = 0;

// Exposed to Python
void led_text(String text) {
    scroll_text = text;
    scroll_x = 13;
    scroll_end = -(int)(text.length() * matrix.textFontWidth());
}

void update_scroll() {
    if (scroll_text.length() == 0 || millis() - last_scroll_ms < SCROLL_MS) return;
    last_scroll_ms = millis();
    matrix.beginDraw();
    matrix.clear();
    if (scroll_x > scroll_end) {
        matrix.text(scroll_text, scroll_x, 1);
        scroll_x--;
    } else {
        scroll_text = "";  // done: leave the matrix blank
    }
    matrix.endDraw();
}

// ---------- main ----------
void setup() {
    Monitor.begin(115200);
    stop_motors();

    pinMode(SERVO_PIN, OUTPUT);
    digitalWrite(SERVO_PIN, LOW);

    matrix.begin();
    matrix.textFont(Font_5x7);
    matrix.stroke(0xFFFFFFFF);
    matrix.clear();

    Wire.begin();
    Wire.beginTransmission(IMU_ADDR);
    imu_found = Wire.endTransmission() == 0;
    if (imu_found) {
        write_reg(REG_PWR_MGMT_1, 0);  // wake from sleep
        write_reg(REG_GYRO_CONFIG, RANGE_MAX);
        write_reg(REG_ACCEL_CONFIG, RANGE_MAX);
        calibrate_gz();
        last_yaw_us = micros();
    }

    Bridge.begin();
    // provide_safe runs these in the loop thread, so nothing races the
    // watchdog or the servo pulses, and I2C calls never overlap
    Bridge.provide_safe("drive", drive);
    Bridge.provide_safe("servo", servo);
    Bridge.provide_safe("imu_check", imu_check);
    Bridge.provide_safe("imu_read", imu_read);
    Bridge.provide_safe("yaw", yaw);
    Bridge.provide_safe("led_text", led_text);
    Monitor.println(imu_found ? "dug-bot: ready" : "dug-bot: ready, IMU not found");
}

void loop() {
    if (imu_found) update_yaw();
    update_scroll();
    if (!stopped && millis() - last_cmd_ms > WATCHDOG_MS) {
        stop_motors();
        Monitor.println("watchdog: no drive command, motors stopped");
    }
    if (pulses_left > 0) {  // one servo pulse per loop, 20 ms apart
        digitalWrite(SERVO_PIN, HIGH);
        delayMicroseconds(target_us);
        digitalWrite(SERVO_PIN, LOW);
        pulses_left--;
        delay(20);
    }
}
