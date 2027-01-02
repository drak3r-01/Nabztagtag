// Les danses : le format binaire du serveur, joué sur les lumières et les oreilles.
#pragma once
#include "ears.h"
#include "lights.h"

namespace luno {

class Dance {
 public:
  Dance(Ears& ears, Lights& lights) : ears(ears), lights(lights) {}
  void start(const string& body);
  void stop() { body.clear(); }
  bool running() const { return !body.empty(); }
  // `quiet` : aucun son ne joue ; `held` : la musique s'est interrompue.
  void tick(bool quiet, bool held = false);
  void setPalette(int number);
  Rgb palette[8];
  bool wantsJingle = false;

 private:
  int command();  // rend la longueur de la commande, 0 à la fin
  Ears& ears;
  Lights& lights;
  string body;
  size_t at = 0;
  uint32_t next = 0, paused = 0;
  int unit = 0, chance = 0;
  bool back[2] = {}, idle = true;
};

// Une danse lente inventée sur le moment, pour s'étirer.
string stretch();

}  // namespace luno
