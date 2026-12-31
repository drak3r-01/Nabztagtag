#include "eyes.h"

#include <algorithm>
#include <cmath>

namespace luno {

void Eyes::look(float lx, float ly, uint32_t ms) {
  toX = lx, toY = ly;
  held = now() + ms;
}

void Eyes::tick() {
  uint32_t t = now();
  float dt = std::min<uint32_t>(t - last, 100) / 1000.f;
  last = t;
  auto ease = [&](float& v, float to, float speed) { v += (to - v) * (1 - expf(-dt * speed)); };
  if (past(blink)) blink = t + 2200 + pick(4500);
  bool shut = int32_t(blink - t) < 130;
  if (past(held) && past(wander)) {
    wander = t + 1200 + pick(4000);
    toX = pick(3) ? (pick(200) - 100) / 140.f : 0;
    toY = pick(3) ? (pick(200) - 100) / 220.f : 0;
  }
  float lids = 1, want = 0, big = 0, lean = 0;
  switch (mood) {
    case Mood::HAPPY: want = 1; break;
    case Mood::LISTENING: big = 1, toX = 0, toY = -0.1f; break;
    case Mood::SURPRISED: big = 1; break;
    case Mood::THINKING: toX = 0.45f * sinf(t / 600.f), toY = -0.5f, lids = 0.75f; break;
    case Mood::SLEEPY: lids = 0.05f, toX = 0, toY = 0.3f; break;
    case Mood::SAD: lean = 1, lids = 0.8f, toY = 0.3f; break;
    default: break;
  }
  if (shut && mood != Mood::HAPPY) lids = 0.05f;
  ease(lid, lids, shut ? 40 : 14);
  ease(joy, want, 12), ease(round, big, 12), ease(tilt, lean, 10);
  ease(x, toX, 9), ease(y, toY, 9);
}

float Eyes::open(int) const { return std::max(lid * (1 - 0.6f * joy), 0.f); }

void Eyes::span(float cy, float size, int& top, int& bottom) const {
  float my = cy + y * size * 0.18f, tall = std::max(size * 0.32f * lid, size * 0.022f);
  top = int(my - tall) - 2, bottom = int(my + tall) + 3;
}

void Eyes::row(int eye, int py, int width, float cx, float cy, float size, uint16_t* line) const {
  // Une pastille verticale, plus ronde quand il écoute, coupée en croissant quand il rit.
  float half = size * (0.17f + 0.05f * round), tall = size * (0.29f - 0.03f * round) * (1 + (mood == Mood::TALKING ? 0.08f * voice : 0));
  tall = std::max(tall * lid, size * 0.022f);
  float r = std::min(half, tall), mx = cx + x * size * 0.2f, my = cy + y * size * 0.18f;
  float dy = py - my;
  float cut = my - tall * 0.1f, bite = half * 1.5f;  // le rond qui creuse le sourire
  for (int px = 0; px < width; px++) {
    float dx = px - mx;
    float qx = std::fabs(dx) - (half - r), qy = std::fabs(dy) - (tall - r);
    float d = sqrtf(std::max(qx, 0.f) * std::max(qx, 0.f) + std::max(qy, 0.f) * std::max(qy, 0.f)) + std::min(std::max(qx, qy), 0.f) - r;
    if (joy > 0.02f) {
      float by = py - (cut + bite * (1.9f - 0.9f * joy));
      d = std::max(d, bite - sqrtf(dx * dx + by * by));
    }
    if (tilt > 0.02f) d = std::max(d, (my - tall * (1.1f - 0.5f * tilt)) + (eye ? dx : -dx) * -0.5f * tilt - py);
    float k = std::clamp(0.5f - d, 0.f, 1.f);
    if (k <= 0) {
      line[px] = 0;
      continue;
    }
    k *= 0.86f + 0.14f * std::clamp(-dy / tall, -1.f, 1.f);  // un peu plus clair en haut
    line[px] = uint16_t(int(colour.r * k) >> 3 << 11 | int(colour.g * k) >> 2 << 5 | int(colour.b * k) >> 3);
  }
}

}  // namespace luno
