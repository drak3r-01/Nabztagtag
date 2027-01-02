// Les yeux : deux écrans ronds, un seul écran large, ou deux simples lumières.
#pragma once
#include "base.h"

namespace luno {

enum class Mood { CALM, HAPPY, LISTENING, TALKING, THINKING, SLEEPY, SURPRISED, SAD };

class Eyes {
 public:
  Mood mood = Mood::CALM;
  Rgb colour{120, 235, 215};
  float voice = 0;  // force du son, pour MOOD::TALKING
  void look(float x, float y, uint32_t ms);  // -1 à 1
  void tick();  // clignements, regard qui se promène

  // Un œil dans un écran de `size` points de haut, centré en (cx, cy).
  // Remplit une ligne ; les couleurs sont en RGB565.
  void row(int eye, int y, int width, float cx, float cy, float size, uint16_t* line) const;
  void span(float cy, float size, int& top, int& bottom) const;  // les lignes qu'il occupe, au plus
  float open(int eye) const;  // 0 fermé, 1 grand ouvert

 private:
  float x = 0, y = 0, toX = 0, toY = 0, lid = 1, joy = 0, round = 0, tilt = 0;
  uint32_t last = 0, blink = 0, wander = 0, held = 0;
};

}  // namespace luno
