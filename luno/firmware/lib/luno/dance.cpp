#include "dance.h"

namespace luno {

enum Op { UNIT = 1, LED = 7, EAR = 8, ALL = 9, OFF = 10, PALETTE = 14, JINGLE = 16, ADVANCE = 17, UNLESS = 18, WAIT = 19, WAY = 20 };

void Dance::setPalette(int number) {
  static const uint32_t SETS[8][7] = {
      {0xFF3B30, 0xFF9500, 0xFFD60A, 0x34C759, 0x00C7BE, 0x007AFF, 0xAF52DE},  // arc-en-ciel
      {0x5B2A86, 0x7D3CB5, 0x9F5BD9, 0xC285F0, 0xE0B0FF, 0xFF7AD9, 0xFF4FA3},  // lilas
      {0xFFFFFF, 0xFFF4E0, 0xFFE8C2, 0xFFDDA6, 0xFFD18A, 0xFFC56E, 0xFFB952},  // bougie
      {0xFF1744, 0xFF5252, 0xFF7043, 0xFF8A65, 0xEC407A, 0xD81B60, 0xAD1457},  // braise
      {0x00E5FF, 0x00B8D4, 0x0091EA, 0x2979FF, 0x3D5AFE, 0x304FFE, 0x1DE9B6},  // lagon
      {0xFFADAD, 0xFFD6A5, 0xFDFFB6, 0xCAFFBF, 0x9BF6FF, 0xA0C4FF, 0xBDB2FF},  // dragée
      {0x2E7D32, 0x558B2F, 0x9E9D24, 0xF9A825, 0x00897B, 0x43A047, 0xC0CA33},  // sous-bois
      {0, 0, 0, 0, 0, 0, 0}};
  int set = number & 7;
  for (int i = 0; i < 7; i++) palette[i] = {uint8_t(SETS[set][i] >> 16), uint8_t(SETS[set][i] >> 8), uint8_t(SETS[set][i])};
  palette[7] = {};
}

void Dance::start(const string& file) {
  stop();
  if (file.size() < 9) return;
  body = file;
  at = 5;  // après la longueur, et la première attente
  next = now();
  unit = 10, chance = pick(30);
  idle = true, paused = 0;
  back[0] = back[1] = false;
  lights.dance.fill({});
}

int Dance::command() {
  auto arg = [&](int i) { return at + i < body.size() ? uint8_t(body[at + i]) : 0; };
  auto zone = [&](int led) { return led > 4 ? BASE : Zone(4 - led); };
  auto side = [&](int e) { return e & 1; };
  switch (arg(0)) {
    case UNIT: unit = 10 * arg(1); return 2;
    case LED: lights.dance[zone(arg(1))] = {uint8_t(arg(2)), uint8_t(arg(3)), uint8_t(arg(4))}; return 7;
    case ALL: lights.dance.fill({uint8_t(arg(1)), uint8_t(arg(2)), uint8_t(arg(3))}); return 4;
    case OFF: lights.dance[zone(arg(1))] = {}; return 2;
    case PALETTE: lights.dance[zone(arg(1))] = palette[arg(2) & 7]; return 3;
    case EAR: ears.go(side(arg(1)), arg(2), arg(3)); return 4;
    case ADVANCE: ears.nudge(side(arg(1)), arg(2), back[side(arg(1))]); return 3;
    case WAY: back[side(arg(1))] = arg(2); return 3;
    case JINGLE: wantsJingle = true; return 1;
    case UNLESS: return chance == arg(1) ? 4 : 4 + (arg(2) << 8 | arg(3));
    case WAIT: return idle && !ears.moving() ? 1 : -1;
  }
  return 0;
}

void Dance::tick(bool quiet, bool held) {
  idle = quiet;
  if (held) {
    if (!paused) paused = now();
    return;
  }
  if (paused) next += now() - paused, paused = 0;
  for (int i = 0; i < 200 && running() && past(next); i++) {
    if (at >= body.size()) return stop();
    int n = command();
    if (!n) return stop();
    if (n < 0) {  // on attend, sans rattraper ensuite le temps passé
      next = now();
      return;
    }
    at += n;
    next += (at < body.size() ? uint8_t(body[at]) : 0) * unit;
    at++;
  }
}

string stretch() {
  string s(4, 0);
  s += char(0);
  auto put = [&](std::initializer_list<int> command, int wait) {
    for (int b : command) s += char(b);
    s += char(wait);
  };
  put({UNIT, 10}, 0);
  const int turns = 3 + pick(3);
  for (int i = 0; i < turns; i++) {
    int colour = pick(7), left = pick(HOLES), right = pick(3) ? left : pick(HOLES);
    put({EAR, LEFT, left, i & 1}, 0);
    put({EAR, RIGHT, right, i & 1}, 0);
    for (int led = 0; led < 5; led++) put({PALETTE, led, (colour + led) % 7}, 3);
    put({WAIT}, 5 + pick(15));
    for (int led = 4; led >= 0; led--) put({OFF, led}, 2);
  }
  put({EAR, LEFT, 0, 0}, 0);
  put({EAR, RIGHT, 0, 0}, 0);
  put({WAIT}, 0);
  s += string(4, 0);
  return s;
}

}  // namespace luno
