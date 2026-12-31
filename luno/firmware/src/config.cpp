#include "config.h"

#include <Preferences.h>

Config config;

template <class F>
static void each(Config& c, F f) {
  f("wifi", c.wifi), f("wifipass", c.wifiPassword), f("server", c.server), f("password", c.password), f("name", c.name);
  f("speaker", c.speaker), f("mic", c.mic), f("nfc", c.nfc), f("radar", c.radar), f("sensors", c.sensors);
  f("screens", c.screens), f("volume", c.volume), f("light", c.light), f("eyes", c.eyes);
  f("motorR", c.motorFlip[0]), f("motorL", c.motorFlip[1]), f("senseR", c.sensorFlip[0]), f("senseL", c.sensorFlip[1]);
  f("zeroR", c.zero[0]), f("zeroL", c.zero[1]);
}

struct Load {
  Preferences& p;
  void operator()(const char* k, std::string& v) { v = p.getString(k, v.c_str()).c_str(); }
  void operator()(const char* k, bool& v) { v = p.getBool(k, v); }
  void operator()(const char* k, int& v) { v = p.getInt(k, v); }
  void operator()(const char* k, uint32_t& v) { v = p.getUInt(k, v); }
};
struct Save {
  Preferences& p;
  void operator()(const char* k, std::string& v) { p.putString(k, v.c_str()); }
  void operator()(const char* k, bool& v) { p.putBool(k, v); }
  void operator()(const char* k, int& v) { p.putInt(k, v); }
  void operator()(const char* k, uint32_t& v) { p.putUInt(k, v); }
};

void Config::load() {
  Preferences p;
  p.begin("luno", true);
  each(*this, Load{p});
  p.end();
}

void Config::save() const {
  Preferences p;
  p.begin("luno", false);
  Config copy = *this;
  each(copy, Save{p});
  p.end();
}
