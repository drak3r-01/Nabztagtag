#include "board.h"

#include <Adafruit_GC9A01A.h>
#include <Adafruit_NeoPixel.h>
#include <Adafruit_ST7789.h>
#include <Wire.h>
#include <driver/i2s_std.h>
#include <esp_timer.h>
#include <nfc.h>

#include <atomic>
#include <mutex>

#include "config.h"
#include "pins.h"

using namespace luno;

namespace luno {
uint32_t now() { return millis(); }
void pause(uint32_t ms) { vTaskDelay(pdMS_TO_TICKS(ms) ? pdMS_TO_TICKS(ms) : 1); }
void say(const string& line) { Serial.println(line.c_str()); }
uint32_t dice() { return esp_random(); }
void spawn(const char* name, int stack, std::function<void()> work) {
  auto* box = new std::function<void()>(std::move(work));
  // Le son passe devant ; le reste laisse le premier cœur au Wi-Fi.
  bool sound = !strcmp(name, "son");
  auto run = [](void* p) {
    auto* w = static_cast<std::function<void()>*>(p);
    (*w)();
    delete w;
    vTaskDelete(nullptr);
  };
  if (xTaskCreatePinnedToCore(run, name, stack, box, sound ? 5 : 2, nullptr, sound ? 1 : 0) != pdPASS) {
    say("plus de mémoire pour la tâche " + string(name) + ", je redémarre");
    pause(200);
    ESP.restart();
  }
}
}  // namespace luno

namespace board {

// --- oreilles ---

static std::atomic<int> way[2], forced[2], steps[2];
static TwoWire* const bus[2] = {&Wire1, &Wire};
static const int* const coils[2] = {pins::RIGHT_EAR, pins::LEFT_EAR};

// Un demi-pas par milliseconde : 4096 par tour de moteur, et l'oreille tourne 1,5 fois plus vite.
static void stepMotors(void*) {
  static const uint8_t PHASES[8] = {0b0001, 0b0011, 0b0010, 0b0110, 0b0100, 0b1100, 0b1000, 0b1001};
  static uint8_t phase[2];
  static bool on[2];
  for (int i = 0; i < 2; i++) {
    int w = forced[i] ? forced[i] : way[i];
    if (!w && !on[i]) continue;
    on[i] = w;
    phase[i] = (phase[i] + (config.motorFlip[i] ? -w : w)) & 7;
    steps[i] += w;
    for (int k = 0; k < 4; k++) digitalWrite(coils[i][k], w && PHASES[phase[i]] >> k & 1);  // au repos, plus de courant
  }
}

int rawAngle(int side) {
  bus[side]->beginTransmission(0x36);
  bus[side]->write(0x0B);  // état, puis angle brut
  if (bus[side]->endTransmission(false) || bus[side]->requestFrom(0x36, 3) != 3) return -1;
  int state = bus[side]->read(), high = bus[side]->read(), low = bus[side]->read();
  return state & 0x20 ? (high & 15) << 8 | low : -1;  // 0x20 : il voit l'aimant
}

void readEars(float angle[2]) {
  if (!config.sensors) {  // sans capteur, on compte les pas ; on suppose les oreilles droites au branchement
    for (int i = 0; i < 2; i++) {
      double turns = steps[i] / (4096 / 1.5);
      angle[i] = turns - floor(turns);
    }
    return;
  }
  static uint32_t retry[2];
  static int misses[2];
  static float last[2] = {-1, -1};
  for (int i = 0; i < 2; i++) {
    if (last[i] < 0 && !past(retry[i])) continue;  // absent : on ne le cherche pas sans cesse
    int raw = config.zero[i] < 0 ? -1 : rawAngle(i);
    if (raw >= 0) {
      float a = ((raw - config.zero[i] + 4096) & 4095) / 4096.f;
      last[i] = config.sensorFlip[i] && a > 0 ? 1 - a : a;
      misses[i] = 0;
    } else if (++misses[i] > 5) {  // une lecture ratée de temps en temps ne compte pas
      last[i] = -1, retry[i] = now() + 2000;
    }
  }
  angle[0] = last[0], angle[1] = last[1];
}

void driveEars(const Ears& ears) {
  for (int i = 0; i < 2; i++) way[i] = ears.motor(i);
}
void turn(int side, int w) { forced[side] = w; }

// --- lumières et tête ---

static Adafruit_NeoPixel strip(PIXELS, pins::LEDS, NEO_GRB + NEO_KHZ800);

void show(const Strip& s) {
  Strip lit = s;
  limit(lit, config.light, 450);
  static Strip before;
  if (lit == before) return;
  before = lit;
  for (int i = 0; i < PIXELS; i++) strip.setPixelColor(i, strip.gamma32(strip.Color(lit[i].r, lit[i].g, lit[i].b)));
  strip.show();
}

bool touched() { return digitalRead(pins::TOUCH); }

// --- haut-parleur ---

struct Amp : Speaker {
  i2s_chan_handle_t channel = nullptr;
  int rate = 0;
  void begin() {
    i2s_chan_config_t c = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    c.auto_clear = true;  // silence quand il n'y a plus rien
    ESP_ERROR_CHECK(i2s_new_channel(&c, &channel, nullptr));
    i2s_std_config_t s = {};
    s.clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(16000);
    s.slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
    s.gpio_cfg.mclk = I2S_GPIO_UNUSED, s.gpio_cfg.din = I2S_GPIO_UNUSED;
    s.gpio_cfg.bclk = gpio_num_t(pins::AMP_BCLK), s.gpio_cfg.ws = gpio_num_t(pins::AMP_LRC), s.gpio_cfg.dout = gpio_num_t(pins::AMP_DIN);
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(channel, &s));
    ESP_ERROR_CHECK(i2s_channel_enable(channel));
    rate = 16000;
  }
  void start(int hz) override {
    if (hz == rate) return;
    i2s_channel_disable(channel);
    i2s_std_clk_config_t clock = I2S_STD_CLK_DEFAULT_CONFIG(uint32_t(hz));
    i2s_channel_reconfig_std_clock(channel, &clock);
    i2s_channel_enable(channel);
    rate = hz;
  }
  void write(const int16_t* samples, int n) override {
    int16_t both[256];  // l'ampli fait la moyenne des deux voies
    for (int i = 0; i < n;) {
      int k = 0;
      for (; k < 128 && i < n; i++) both[2 * k] = both[2 * k + 1] = samples[i], k++;
      size_t done;
      i2s_channel_write(channel, both, k * 4, &done, 1000);
    }
  }
  void stop() override { pause(1500 * 1000 / rate); }  // la fin du son est encore dans le tampon
};
static Amp amp;
Speaker* speaker() { return config.speaker ? &amp : nullptr; }

// --- micro ---

std::function<void(const int16_t*, int)> onVoice;
static std::atomic<bool> listening{false};
void listen(bool on) { listening = on; }

static void micTask() {
  i2s_chan_handle_t mic;
  i2s_chan_config_t c = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_1, I2S_ROLE_MASTER);
  ESP_ERROR_CHECK(i2s_new_channel(&c, nullptr, &mic));
  i2s_std_config_t s = {};
  s.clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(2 * VOICE_RATE);
  s.slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
  s.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;  // broche L/R à la masse
  s.gpio_cfg.mclk = I2S_GPIO_UNUSED, s.gpio_cfg.dout = I2S_GPIO_UNUSED;
  s.gpio_cfg.bclk = gpio_num_t(pins::MIC_SCK), s.gpio_cfg.ws = gpio_num_t(pins::MIC_WS), s.gpio_cfg.din = gpio_num_t(pins::MIC_SD);
  ESP_ERROR_CHECK(i2s_channel_init_std_mode(mic, &s));
  int32_t raw[320];
  int16_t out[160];
  for (;;) {
    if (!listening) {
      pause(20);
      continue;
    }
    i2s_channel_enable(mic);
    float drift = 0;
    for (int skip = 4; listening;) {  // les 80 premières ms sont le réveil du micro
      size_t got = 0;
      if (i2s_channel_read(mic, raw, sizeof raw, &got, 200) != ESP_OK) continue;
      int n = got / 8;
      for (int i = 0; i < n; i++) {
        float v = (raw[2 * i] / 65536.f + raw[2 * i + 1] / 65536.f) / 2;
        drift += (v - drift) * 0.01f;  // l'INMP441 a une tension de repos
        out[i] = constrain((v - drift) * 8, -32000.f, 32000.f);
      }
      if (skip) skip--;
      else if (onVoice) onVoice(out, n);
    }
    i2s_channel_disable(mic);
  }
}

// --- yeux ---

static void lightTo(int percent) { ledcWrite(pins::LCD_LIGHT, percent * 255 / 100); }
void backlight(bool awake) {
  static int before = -1;
  int want = awake ? max(15, config.light) : 0;
  if (config.screens && want != before) lightTo(before = want);
}

// Ne redessine que les lignes où l'œil est, ou était.
template <class Screen>
static void drawBand(Screen& screen, const Eyes& eyes, int eye, int x0, int width, int height, float cx, int& top, int& bottom) {
  static uint16_t line[320];
  float cy = height / 2.f;
  int a, b;
  eyes.span(cy, height, a, b);
  a = constrain(a, 0, height - 1), b = constrain(b, a, height - 1);
  int from = min(a, top), to = max(b, bottom);
  top = a, bottom = b;
  screen.startWrite();
  screen.setAddrWindow(x0, from, width, to - from + 1);
  for (int y = from; y <= to; y++) eyes.row(eye, y, width, cx, cy, height, line), screen.writePixels(line, width);
  screen.endWrite();
}

static void eyesTask(const Eyes& live) {
  int top[2] = {0, 0}, bottom[2];
  SPI.begin(pins::LCD_SCLK, -1, pins::LCD_MOSI, -1);
  if (config.screens == 2) {
    const int W = 240;
    bottom[0] = bottom[1] = W - 1;
    Adafruit_GC9A01A left(&SPI, pins::LCD_DC, pins::LCD_CS_LEFT, -1), right(&SPI, pins::LCD_DC, pins::LCD_CS_RIGHT, -1);
    for (auto* s : {&left, &right}) s->begin(40000000), s->setRotation(2), s->fillScreen(0);  // broches en bas : l'image se retourne
    for (;; pause(15)) {
      const Eyes eyes = live;  // une image, un seul état
      // L'œil 0 est à gauche quand on le regarde en face : c'est donc son œil droit.
      drawBand(right, eyes, 0, 0, W, W, W / 2.f, top[0], bottom[0]);
      drawBand(left, eyes, 1, 0, W, W, W / 2.f, top[1], bottom[1]);
    }
  }
  const int W = 320, H = 170;
  bottom[0] = bottom[1] = H - 1;
  Adafruit_ST7789 wide(&SPI, pins::LCD_CS_LEFT, pins::LCD_DC, -1);
  wide.init(H, W);
  wide.setSPISpeed(40000000);
  wide.setRotation(1);
  wide.fillScreen(0);
  for (;; pause(15)) {
    const Eyes eyes = live;
    drawBand(wide, eyes, 0, 0, W / 2, H, 95, top[0], bottom[0]);
    drawBand(wide, eyes, 1, W / 2, W / 2, H, 65, top[1], bottom[1]);
  }
}

void drawEyes(Eyes& eyes) {
  if (!config.screens) return;
  ledcAttach(pins::LCD_LIGHT, 5000, 8);
  lightTo(0);
  spawn("yeux", 6144, [&eyes] { eyesTask(eyes); });
}

// --- puces ---

static std::mutex tagMutex;
static string tagSeen;
bool newTag(string& hex) {
  std::lock_guard<std::mutex> lock(tagMutex);
  hex.swap(tagSeen);
  tagSeen.clear();
  return !hex.empty();
}

static bool nfcAsk(const string& command, string& data, int wait) {
  const int WHERE = 0x24;
  string frame = nfcCommand(command);
  Wire.beginTransmission(WHERE);
  Wire.write(reinterpret_cast<const uint8_t*>(frame.data()), frame.size());
  if (Wire.endTransmission()) return false;
  auto read = [&](size_t size, uint32_t ms) {
    for (uint32_t end = now() + ms; !past(end); pause(5)) {
      if (Wire.requestFrom(WHERE, int(size)) != size) continue;
      string raw;
      while (Wire.available()) raw += char(Wire.read());
      if (raw[0] & 1) return raw;  // le premier octet dit s'il est prêt
    }
    return string();
  };
  return !read(7, 50).empty() && nfcAnswer(read(32, wait), command[0], data);
}

static void nfcTask() {
  string data;
  bool ready = false;
  for (;; pause(ready ? 150 : 2000)) {
    if (!ready) {
      ready = nfcAsk(string("\x14\x01\x14\x00", 4), data, 100)          // mode normal
              && nfcAsk(string("\x32\x05\xFF\x01\x02", 5), data, 100);  // ne cherche pas sans fin
      say(ready ? "lecteur de puces prêt" : "le lecteur de puces ne répond pas");
      continue;
    }
    static int silent = 0;
    if (!nfcAsk(string("\x4A\x01\x00", 3), data, 200)) {
      if (++silent > 20) ready = false, silent = 0;
      continue;
    }
    silent = 0;
    string hex = nfcTag(data);
    if (hex.empty()) continue;
    std::lock_guard<std::mutex> lock(tagMutex);
    tagSeen = hex;
  }
}

bool someone() { return config.radar && digitalRead(pins::PRESENCE); }

void begin() {
  for (auto* ear : coils)
    for (int k = 0; k < 4; k++) pinMode(ear[k], OUTPUT), digitalWrite(ear[k], LOW);
  pinMode(pins::TOUCH, INPUT_PULLDOWN);
  Wire.begin(pins::SDA_LEFT, pins::SCL_LEFT, 400000);
  Wire1.begin(pins::SDA_RIGHT, pins::SCL_RIGHT, 400000);
  Wire.setTimeOut(20), Wire1.setTimeOut(20);
  strip.begin();
  strip.show();
  esp_timer_create_args_t t = {};
  t.callback = stepMotors, t.name = "moteurs";
  esp_timer_handle_t timer;
  ESP_ERROR_CHECK(esp_timer_create(&t, &timer));
  ESP_ERROR_CHECK(esp_timer_start_periodic(timer, 1000));
  if (config.speaker) amp.begin();
  if (config.mic) spawn("micro", 8192, micTask);
  if (config.nfc) spawn("puces", 4096, nfcTask);
  if (config.radar) pinMode(pins::PRESENCE, INPUT_PULLDOWN);
}

}  // namespace board
