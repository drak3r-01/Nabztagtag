// Deux oreilles motorisées, chacune avec un capteur qui dit où elle est vraiment.
#pragma once
#include "base.h"

namespace luno {

const int HOLES = 17;  // positions par tour, comme le protocole : 0 en haut, 5 devant, 10 en bas, 15 derrière
enum Side { RIGHT = 0, LEFT = 1 };  // l'ordre des danses

class Ears {
 public:
  // position : au-delà de 16, des tours en plus. backward : par l'arrière.
  void go(int side, int position, bool backward = false);
  void nudge(int side, int steps, bool backward);  // de tant de crans
  void stop();
  // À appeler souvent, avec l'angle de chaque capteur (0 à 1 tour, négatif s'il ne répond pas).
  void tick(const float angle[2]);
  int motor(int side) const { return ear[side].way; }  // -1, 0 ou 1
  bool moving() const { return ear[0].way || ear[1].way; }
  bool present(int side) const { return ear[side].seen; }
  bool stuck(int side) const { return ear[side].stuck; }
  int position(int side) const;
  float angle(int side) const { return ear[side].angle; }
  // Vrai une fois, quand quelqu'un a fini de tourner une oreille à la main.
  bool touched();
  int turned = -1;  // la dernière touchée

 private:
  struct Ear {
    float angle = 0, held = 0, left = 0;  // tours ; `left` : ce qui reste à faire
    int way = 0;
    bool seen = false, stuck = false;
    uint32_t moved = 0, settle = 0;
    float before = 0;
  } ear[2];
  bool handling = false, told = false;
  uint32_t handled = 0;
};

}  // namespace luno
