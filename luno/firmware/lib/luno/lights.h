// Les lumières : cinq zones pour le protocole, dix-huit pixels sur Luno.
#pragma once
#include <array>

#include "base.h"

namespace luno {

enum Zone { NOSE, BELLY_LEFT, BELLY_MIDDLE, BELLY_RIGHT, BASE, ZONES };
enum Service { WEATHER = 1, STOCK = 2, TRAFFIC = 3, EAR_LEFT = 4, EAR_RIGHT = 5, MAIL = 6, AIR = 7, MESSAGES = 8, BASE_COLOUR = 9, TAICHI = 14 };

const int HALO = 12;  // pixels de l'anneau du socle, de la prise vers son côté gauche, devant, puis son côté droit
// Ordre du ruban : nez, ventre (gauche, milieu, droite), anneau, puis un pixel par œil.
const int PIXELS = 4 + HALO + 2;
using Strip = std::array<Rgb, PIXELS>;

struct Lights {
  std::map<int, int> shown;  // service : valeur
  std::array<Rgb, ZONES> dance{};

  void ambient(uint32_t t, std::array<Rgb, ZONES>& zones) const;
  enum Halo { PLAIN, SPIN, VOICE };
  // `level` : la force du son, 0 à 1, pour VOICE.
  static Strip paint(const std::array<Rgb, ZONES>& zones, Halo halo, float level, uint32_t t);
};
// Baisse tout d'un coup si le ruban demanderait plus que l'alimentation ne donne.
void limit(Strip& strip, int brightness, int milliamps);

}  // namespace luno
