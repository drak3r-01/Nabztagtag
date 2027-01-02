#include "portal.h"

#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Update.h>
#include <WebServer.h>
#include <WiFi.h>

#include "board.h"
#include "config.h"

using namespace luno;

namespace portal {

static WebServer web(80);
static DNSServer dns;
static Brain* luno_;
static bool setup_, updated;
static uint32_t restart;

const char STYLE[] = R"(<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Luno</title><style>
:root{color-scheme:light dark;--a:#d5633c;--b:light-dark(#f3efe6,#20241f);--c:light-dark(#fff,#2c322a);--i:light-dark(#263126,#eceee6)}
body{margin:0 auto;padding:20px;max-width:560px;font:16px/1.5 system-ui;background:var(--b);color:var(--i)}h1{margin:0}h2{font-size:18px;margin:0 0 8px}
section{background:var(--c);border-radius:18px;padding:18px;margin:16px 0}label{display:block;margin:12px 0}input,select{font:inherit;width:100%;box-sizing:border-box;padding:10px;border:1px solid #8888;border-radius:10px;background:transparent;color:inherit}
input[type=checkbox]{width:22px;height:22px;vertical-align:-5px;margin-right:8px}input[type=range]{padding:0}input[type=color]{height:44px;padding:4px}
button{font:inherit;font-weight:600;border:0;border-radius:12px;padding:12px 18px;margin:4px 4px 4px 0;background:var(--a);color:#fff}button.soft{background:#8883;color:inherit}small{opacity:.75}</style>)";

static string field(const char* label, const char* name, const string& value, const char* more = "") {
  return string("<label>") + label + "<input name=" + name + " value=\"" + escape(value) + "\" " + more + "></label>";
}
static string box(const char* label, const char* name, bool on) { return string("<label><input type=checkbox name=") + name + (on ? " checked>" : ">") + label + "</label>"; }

static bool allowed(bool changes) {
  if (!config.password.empty() && !web.authenticate("luno", config.password.c_str())) {
    web.requestAuthentication(DIGEST_AUTH, "Luno");
    return false;
  }
  // Une page d'un autre site ne doit pas pouvoir le commander.
  String from = web.header("Origin");
  if (changes && from.length() && from != "null" && from != "http://" + web.hostHeader()) {
    web.send(403, "text/plain", "autre site");
    return false;
  }
  return true;
}

static void page() {
  if (!allowed(false)) return;
  Brain& b = *luno_;
  string h = STYLE;
  h += "<h1>" + escape(config.name) + "</h1><p>";
  h += WiFi.isConnected() ? "Wi-Fi : " + escape(WiFi.SSID().c_str()) + ", " + WiFi.localIP().toString().c_str() + ". " : "Pas encore de Wi-Fi. ";
  h += b.link.online() ? "Relié à son serveur." : config.server.empty() ? "Pas de serveur réglé." : "Le serveur ne répond pas.";
  h += "</p><form method=post action=/save><section><h2>Réseau</h2>";
  h += field("Nom du Wi-Fi (2,4 GHz)", "wifi", config.wifi, "required maxlength=32");
  h += field("Mot de passe du Wi-Fi", "wifipass", "", config.wifiPassword.empty() ? "type=password maxlength=63" : "type=password maxlength=63 placeholder='inchangé'");
  h += field("Adresse du serveur", "server", config.server, "placeholder='192.168.1.20:8080' maxlength=80");
  h += field("Mot de passe de cette page", "password", "", config.password.empty() ? "type=password required minlength=8 autocomplete=new-password" : "type=password minlength=8 autocomplete=new-password placeholder='inchangé'");
  h += "<small>Identifiant : luno</small></section><section><h2>Ce qui est monté</h2>";
  h += box("Haut-parleur", "speaker", config.speaker) + box("Micro", "mic", config.mic) + box("Lecteur de puces NFC", "nfc", config.nfc) + box("Détecteur de présence", "radar", config.radar) + box("Capteurs d'oreilles", "sensors", config.sensors);
  h += "<label>Yeux<select name=screens>";
  const char* EYES[] = {"deux lumières, sans écran", "un écran large (ST7789, 1,9 pouce)", "deux écrans ronds (GC9A01, 1,28 pouce)"};
  for (int i = 0; i < 3; i++) h += "<option value=" + std::to_string(i) + (config.screens == i ? " selected>" : ">") + EYES[i];
  h += "</select></label></section><section><h2>Caractère</h2>";
  h += field("Son nom", "name", config.name, "maxlength=30");
  h += field("Volume", "volume", std::to_string(config.volume), "type=range min=0 max=100");
  h += field("Lumière", "light", std::to_string(config.light), "type=range min=5 max=100");
  char colour[8];
  snprintf(colour, sizeof colour, "#%06x", unsigned(config.eyes & 0xFFFFFF));
  h += field("Couleur des yeux", "eyes", colour, "type=color");
  h += "</section><button>Enregistrer et redémarrer</button></form><section><h2>Oreilles</h2>";
  for (int i : {1, 0}) {
    int raw = board::rawAngle(i);
    h += string("<p>") + (i ? "Gauche" : "Droite") + " : " + (!config.sensors ? "sans capteur, à mettre droite avant de brancher" : raw < 0 ? "capteur ou aimant absent" : config.zero[i] < 0 ? "à étalonner" : "position " + std::to_string(b.ears.position(i))) + (b.ears.stuck(i) ? ", bloquée" : "") + "</p>";
  }
  h += "<p><small>Mettez les deux oreilles bien droites vers le haut, puis étalonnez. Si une oreille part ensuite vers l'arrière au lieu de l'avant, inversez-la et étalonnez de nouveau.</small></p>"
       "<form method=post action=/ears><button name=do value=zero>Étalonner</button><button class=soft name=do value=flipL>Inverser la gauche</button><button class=soft name=do value=flipR>Inverser la droite</button></form></section>"
       "<section><h2>Mise à jour</h2><form method=post action=/update enctype=multipart/form-data><input type=file name=f accept=.bin required><button>Installer</button></form>"
       "<small>Version du " __DATE__ ". S'il ne redémarre pas bien, il revient tout seul à la version d'avant.</small></section>";
  web.send(200, "text/html; charset=utf-8", h.c_str());
}

static void done(const char* text, bool reboot) {
  string h = STYLE;
  h += string("<section><h2>") + text + "</h2><a href=/>Retour</a></section>";
  web.send(200, "text/html; charset=utf-8", h.c_str());
  if (reboot) restart = now() + 1500;
}

static void save() {
  if (!allowed(true)) return;
  auto text = [](const char* name) { return string(web.arg(name).c_str()); };
  string password = text("password"), wifi = text("wifi");
  if (config.password.empty() && password.size() < 8) return done("Choisissez un mot de passe d'au moins 8 caractères pour cette page.", false);
  if (wifi.empty()) return done("Il manque le nom du Wi-Fi.", false);
  if (!text("wifipass").empty() || wifi != config.wifi) config.wifiPassword = text("wifipass");
  config.wifi = wifi, config.server = text("server");
  if (starts(config.server, "http://")) config.server.erase(0, 7);
  config.server = config.server.substr(0, config.server.find('/'));
  if (!password.empty()) config.password = password;
  if (!text("name").empty()) config.name = text("name");
  config.speaker = web.hasArg("speaker"), config.mic = web.hasArg("mic"), config.nfc = web.hasArg("nfc"), config.radar = web.hasArg("radar"), config.sensors = web.hasArg("sensors");
  config.screens = constrain(number(text("screens")), 0, 2);
  config.volume = constrain(number(text("volume"), 60), 0, 100), config.light = constrain(number(text("light"), 40), 5, 100);
  if (text("eyes").size() == 7) config.eyes = strtoul(text("eyes").c_str() + 1, nullptr, 16);
  config.save();
  done("Enregistré. Luno redémarre.", true);
}

static void ears() {
  if (!allowed(true)) return;
  String what = web.arg("do");
  if (what == "flipL") config.motorFlip[LEFT] = !config.motorFlip[LEFT];
  if (what == "flipR") config.motorFlip[RIGHT] = !config.motorFlip[RIGHT];
  if (what != "zero") config.save();
  string result = what == "zero" ? "" : "Inversée. Remettez les oreilles droites et étalonnez.";
  if (what == "zero") {
    // Droites, on note l'angle ; puis on avance un peu pour savoir dans quel sens le capteur compte.
    luno_->ears.stop();
    board::driveEars(luno_->ears);
    for (int i : {LEFT, RIGHT}) {
      const char* name = i ? "Gauche" : "Droite";
      int start = board::rawAngle(i);
      if (start < 0) {
        result += string(name) + " : capteur ou aimant introuvable. ";
        continue;
      }
      board::turn(i, 1);
      pause(700);
      board::turn(i, 0);
      int moved = ((board::rawAngle(i) - start + 6144) & 4095) - 2048;
      if (abs(moved) < 200) {
        result += string(name) + " : le moteur ne la fait pas tourner. ";
        continue;
      }
      config.zero[i] = start, config.sensorFlip[i] = moved < 0;
      result += string(name) + " : c'est bon. ";
    }
    config.save();
  }
  done(result.c_str(), false);
}

static void receive() {
  HTTPUpload& u = web.upload();
  static bool ok;
  if (u.status == UPLOAD_FILE_START) ok = allowed(true) && Update.begin(UPDATE_SIZE_UNKNOWN), updated = false;
  if (u.status == UPLOAD_FILE_WRITE && ok) ok = Update.write(u.buf, u.currentSize) == u.currentSize;
  if (u.status == UPLOAD_FILE_END && ok) updated = Update.end(true);
  if (u.status == UPLOAD_FILE_ABORTED) Update.abort();
}

void begin(Brain& brain, bool setup) {
  luno_ = &brain, setup_ = setup;
  if (setup) {
    WiFi.mode(WIFI_AP_STA);
    WiFi.softAP("Luno", "lapin-luno");
    dns.start(53, "*", WiFi.softAPIP());  // le téléphone ouvre la page tout seul
  }
  MDNS.begin("luno");
  MDNS.addService("http", "tcp", 80);
  static const char* wanted[] = {"Origin"};
  web.collectHeaders(wanted, 1);
  web.on("/", HTTP_GET, page);
  web.on("/save", HTTP_POST, save);
  web.on("/ears", HTTP_POST, ears);
  web.on("/update", HTTP_POST, [] {
    if (!allowed(true)) return;
    string why = updated ? "" : "Mise à jour refusée : " + string(Update.errorString()) + ". Luno garde sa version.";
    done(updated ? "Installée. Luno redémarre." : why.c_str(), updated);
  }, receive);
  web.onNotFound([] {
    web.sendHeader("Location", setup_ ? "http://" + WiFi.softAPIP().toString() + "/" : String("/"));
    web.send(302);
  });
  web.begin();
}

void tick() {
  if (setup_) dns.processNextRequest();
  web.handleClient();
  if (restart && past(restart)) ESP.restart();
}
bool settingUp() { return setup_; }

}  // namespace portal
