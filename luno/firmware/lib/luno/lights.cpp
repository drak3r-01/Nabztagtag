#include "lights.h"

#include <cmath>

namespace luno {

static float wave(uint32_t t, uint32_t period) { return 0.5f - 0.5f * cosf(2 * float(M_PI) * (t % period) / period); }
static Rgb mix(Rgb a, Rgb b, float k) { return {uint8_t(a.r + (b.r - a.r) * k), uint8_t(a.g + (b.g - a.g) * k), uint8_t(a.b + (b.b - a.b) * k)}; }

const Rgb SUN{255, 150, 20}, SKY{50, 110, 255}, WATER{0, 80, 255}, SNOW{210, 225, 255}, GOOD{30, 220, 90}, WARN{255, 130, 0}, BAD{255, 20, 20}, POST{170, 60, 255}, BLACK{};

// Ce que montre le ventre pour un service. t : le temps depuis qu'il est affiché.
static void belly(int service, int value, uint32_t t, Rgb out[3]) {
  for (int i = 0; i < 3; i++) {
    Rgb& c = out[i];
    c = BLACK;
    switch (service) {
      case WEATHER:
        if (value == 0) c = scale(SUN, 0.55f + 0.45f * wave(t, 5000));                       // soleil
        else if (value == 1) c = mix(SKY, SUN, wave(t + i * 1300, 6000));                    // éclaircies
        else if (value == 2) c = scale(SNOW, 0.15f + 0.2f * wave(t + i * 900, 7000));        // brouillard
        else if (value == 3) c = scale(WATER, powf(1 - (t + i * 370) % 1100 / 1100.f, 2));   // gouttes
        else if (value == 4) c = scale(SNOW, powf(wave(t + i * 1400, 4200), 3));             // flocons
        else c = t % 3700 < 90 || (t % 3700 > 180 && t % 3700 < 240) ? SNOW : scale(WATER, 0.25f + 0.2f * wave(t + i * 500, 1500));  // orage
        break;
      case STOCK: {  // un point qui monte ou qui descend, d'autant plus vite que ça bouge
        int trend = value - 3, speed = trend ? 1500 / std::abs(trend) : 3000;
        int spot = trend ? int(t / (speed / 3)) % 4 : 1;
        if (trend < 0) spot = 2 - spot;
        if (spot == i) c = trend > 0 ? GOOD : trend < 0 ? BAD : scale(SUN, wave(t, 3000));
        break;
      }
      case TRAFFIC:  // plus c'est bouché, plus c'est rouge et rapide
        c = scale(mix(GOOD, BAD, value / 6.f), wave(t + i * 300, 3000 - value * 380));
        break;
      case MAIL:  // une, deux, trois lumières
        if (i < value) c = scale(POST, 0.3f + 0.7f * wave(t, 2500));
        break;
      case AIR:
        c = scale(value < 5 ? mix(GOOD, WARN, value / 5.f) : mix(WARN, BAD, (value - 5) / 5.f), 0.35f + 0.65f * wave(t, 4500));
        break;
    }
  }
}

void Lights::ambient(uint32_t t, std::array<Rgb, ZONES>& zones) const {
  auto value = [&](int service) {
    auto it = shown.find(service);
    return it == shown.end() ? -1 : it->second;
  };
  std::vector<int> services;
  for (int s : {WEATHER, STOCK, TRAFFIC, MAIL, AIR})
    if (value(s) >= 0) services.push_back(s);
  Rgb three[3];
  const uint32_t EACH = 8000;
  if (!services.empty()) {
    int s = services[t / EACH % services.size()];
    belly(s, value(s), t % EACH, three);
    float edge = std::min(1.f, std::min(t % EACH, EACH - t % EACH) / 400.f);
    for (Rgb& c : three) c = scale(c, edge);
  }
  for (int i = 0; i < 3; i++) zones[BELLY_LEFT + i] = three[i];
  int messages = value(MESSAGES);
  uint32_t beat = t % 2400;
  zones[NOSE] = messages > 0 && (beat < 200 || (messages > 1 && beat > 400 && beat < 600)) ? POST : BLACK;
  int bits = value(BASE_COLOUR);
  if (bits < 0) bits = 5;
  Rgb base{uint8_t(bits & 4 ? 255 : 0), uint8_t(bits & 2 ? 200 : 0), uint8_t(bits & 1 ? 255 : 0)};
  zones[BASE] = scale(base, 0.08f + 0.6f * powf(wave(t, 6500), 2));
}

Strip Lights::paint(const std::array<Rgb, ZONES>& zones, Halo halo, float level, uint32_t t) {
  Strip strip{};
  for (int i = 0; i < 4; i++) strip[i] = zones[i];
  for (int i = 0; i < HALO; i++) {
    float k = 1;
    if (halo == SPIN) k = powf(1 - ((i * 1000 / HALO + 1000 - t % 1000) % 1000) / 1000.f, 3);
    if (halo == VOICE) k = 0.12f + 0.88f * level * (0.6f + 0.4f * sinf(t / 90.f + i * 1.7f));
    strip[4 + i] = scale(zones[BASE], k);
  }
  return strip;
}

void limit(Strip& strip, int brightness, int milliamps) {
  float sum = 0;
  for (Rgb& c : strip) {
    c = scale(c, brightness / 100.f);
    sum += (c.r + c.g + c.b) * 20 / 255.f + 1;  // 20 mA par couleur, 1 au repos
  }
  if (sum > milliamps)
    for (Rgb& c : strip) c = scale(c, milliamps / sum);
}

}  // namespace luno
