// Luno, un lapin moderne pour ESP32-S3. Il parle au serveur « Terrier » de ce dépôt.
#include <Arduino.h>
#include <WiFi.h>
#include <esp_mac.h>
#include <esp_ota_ops.h>

#include "board.h"
#include "config.h"
#include "portal.h"

using namespace luno;

SET_LOOP_TASK_STACK_SIZE(16 * 1024);
// Une mise à jour n'est gardée qu'après avoir tourné : voir loop().
extern "C" bool verifyRollbackLater() { return true; }

static Brain* brain;

static string address() {
  uint8_t m[6];
  char text[13];
  esp_read_mac(m, ESP_MAC_WIFI_STA);
  snprintf(text, sizeof text, "%02x%02x%02x%02x%02x%02x", m[0], m[1], m[2], m[3], m[4], m[5]);
  return text;
}

void setup() {
  Serial.begin(115200);
  config.load();
  board::begin();
  // La main sur la tête au branchement, pendant dix secondes : retour à la page de réglage, sans mot de passe.
  uint32_t held = now() + 10000;
  Strip s{};
  while (board::touched() && !past(held)) s[0] = {255, 120, 0}, board::show(s), pause(20);
  bool forgot = board::touched() && past(held);
  if (forgot) config.password.clear(), config.wifi.clear(), config.save(), say("réglages Wi-Fi et mot de passe effacés");

  Parts parts;
  parts.speaker = config.speaker, parts.mic = config.mic, parts.listen = board::listen;
  brain = new Brain(board::speaker(), parts);
  board::onVoice = [](const int16_t* data, int n) { brain->heard(data, n); };
  brain->player.volume = config.volume;
  brain->eyes.colour = {uint8_t(config.eyes >> 16), uint8_t(config.eyes >> 8), uint8_t(config.eyes)};
  board::drawEyes(brain->eyes);

  bool setup = config.wifi.empty();
  if (!setup) {
    WiFi.mode(WIFI_STA);
    WiFi.setHostname("luno");
    WiFi.setSleep(false);  // sinon la radio hoquette
    WiFi.setAutoReconnect(true);
    WiFi.begin(config.wifi.c_str(), config.wifiPassword.c_str());
  }
  portal::begin(*brain, setup);
  brain->link.describe("model", "luno");
  brain->link.describe("firmware_name", "Luno, " __DATE__);
  brain->link.describe("server_url", config.server);
  brain->link.describe("wifi_ssid", base64(config.wifi));
  brain->begin(config.server, address());
}

void loop() {
  static uint32_t awake = now();
  static bool kept = false, wasOnline = false;
  float angle[2];
  board::readEars(angle);
  brain->tick(board::touched(), angle);
  board::driveEars(brain->ears);
  board::backlight(!brain->asleep());

  Strip s = brain->strip();
  if (portal::settingUp())  // orange, qui tourne : il attend ses réglages
    for (int i = 0; i < HALO; i++) s[4 + i] = scale({255, 110, 0}, ((i * 1024 / HALO + now() / 4) & 1023) / 1023.f);
  board::show(s);

  string hex;
  if (config.nfc && board::newTag(hex)) brain->tag(hex);
  if (config.radar) brain->someone(board::someone());
  portal::tick();

  bool online = WiFi.isConnected();
  if (online && !wasOnline) brain->link.describe("net_ip", WiFi.localIP().toString().c_str()), say("Wi-Fi : " + string(WiFi.localIP().toString().c_str()));
  wasOnline = online;
  // Une minute et demie sans planter, et la page de réglage joignable : cette version est bonne.
  if (!kept && past(awake + 90000) && (online || portal::settingUp())) esp_ota_mark_app_valid_cancel_rollback(), kept = true;
  delay(8);
}
