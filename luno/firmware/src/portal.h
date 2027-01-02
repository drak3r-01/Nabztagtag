// La page de réglage de Luno, et ses mises à jour.
#pragma once
#include <brain.h>

namespace portal {
void begin(luno::Brain& brain, bool setup);  // setup : Luno crée son propre réseau Wi-Fi
void tick();
bool settingUp();
}  // namespace portal
