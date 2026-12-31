#include "ears.h"

#include <cmath>

namespace luno {

static float wrap(float a) { return a - floorf(a); }
static float shortest(float a) { return a - roundf(a); }
const float CLOSE = 0.008f;  // 3 degrés

int Ears::position(int side) const { return int(lroundf(ear[side].angle * HOLES)) % HOLES; }

void Ears::go(int side, int position, bool backward) {
  Ear& e = ear[side & 1];
  if (!e.seen) return;
  int loops = std::abs(position) / HOLES, hole = ((position % HOLES) + HOLES) % HOLES;
  float gap = shortest(float(hole) / HOLES - e.angle);
  e.stuck = false;
  e.moved = now();
  e.before = e.angle;
  if (std::fabs(gap) < CLOSE) gap = 0;
  else gap = backward ? wrap(-gap) : wrap(gap);
  e.left = gap + loops;
  e.way = e.left > 0 ? (backward ? -1 : 1) : 0;
}

void Ears::nudge(int side, int steps, bool backward) {
  Ear& e = ear[side & 1];
  if (!e.seen || steps <= 0) return;
  int to = position(side & 1) + (backward ? -steps : steps);
  go(side, ((to % HOLES) + HOLES) % HOLES, backward);
}

void Ears::stop() {
  for (Ear& e : ear) {
    if (e.way) e.settle = now() + 400;
    e.way = 0, e.left = 0;
  }
}

void Ears::tick(const float angle[2]) {
  for (int i = 0; i < 2; i++) {
    Ear& e = ear[i];
    if (angle[i] < 0) {
      e.seen = false, e.way = 0;
      continue;
    }
    if (!e.seen) e.seen = true, e.angle = e.held = angle[i], e.settle = now() + 400;
    float step = shortest(angle[i] - e.angle);
    e.angle = angle[i];
    if (e.way) {
      e.left -= step * e.way;
      if (std::fabs(shortest(e.angle - e.before)) > 0.01f) e.before = e.angle, e.moved = now();
      if (past(e.moved + 1500)) e.stuck = true;  // retenue, ou l'aimant est tombé
      if (e.left < CLOSE || e.stuck) e.way = 0, e.left = 0, e.settle = now() + 400;
      e.held = e.angle;
      continue;
    }
    if (!past(e.settle)) e.held = e.angle;
    if (std::fabs(shortest(e.angle - e.held)) > 0.6f / HOLES) {  // une main
      e.held = e.angle;
      handling = true, handled = now(), turned = i;
    }
  }
  if (handling && past(handled + 1200)) handling = false, told = true;
}

bool Ears::touched() {
  bool t = told;
  told = false;
  return t;
}

}  // namespace luno
