// Le matériel de Luno.
#pragma once
#include <audio.h>
#include <ears.h>
#include <eyes.h>
#include <lights.h>

namespace board {
void begin();
bool touched();

// Oreilles. Les angles sont en tours, 0 en haut ; négatifs si le capteur se tait.
void readEars(float angle[2]);
void driveEars(const luno::Ears& ears);
int rawAngle(int side);           // 0 à 4095, -1 sans réponse
void turn(int side, int way);     // pour l'étalonnage : force un moteur, 0 pour le rendre
void show(const luno::Strip& strip);

luno::Speaker* speaker();
void listen(bool on);             // ouvre le micro, qui appelle `onVoice`
extern std::function<void(const int16_t*, int)> onVoice;
void drawEyes(luno::Eyes& eyes);  // démarre la tâche qui dessine
void backlight(bool awake);
bool newTag(std::string& hex);
bool someone();
}  // namespace board
