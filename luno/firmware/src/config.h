// Les réglages, gardés dans la mémoire de la carte.
#pragma once
#include <string>

struct Config {
  std::string wifi, wifiPassword, server, password, name = "Luno";
  bool speaker = true, mic = false, nfc = false, radar = false, sensors = true;
  int screens = 0;  // 0 aucun, 1 un écran large, 2 deux écrans ronds
  int volume = 60, light = 40;
  uint32_t eyes = 0x78EBD7;
  // Par oreille (droite, gauche) : sens du moteur, sens du capteur, angle brut quand elle est droite.
  bool motorFlip[2] = {true, false}, sensorFlip[2] = {false, false};
  int zero[2] = {-1, -1};  // -1 : jamais étalonnée

  void load();
  void save() const;
};
extern Config config;
