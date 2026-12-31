// Les trames du lecteur de puces PN532, sans le matériel.
#pragma once
#include "base.h"

namespace luno {
string nfcCommand(const string& bytes);  // de "\x4A\x01\x00" à la trame complète
// La réponse à la commande `code`, sans son en-tête ; faux si la trame est mauvaise.
bool nfcAnswer(const string& raw, uint8_t code, string& data);
string nfcTag(const string& listed);  // l'identifiant de la puce en hexadécimal, vide s'il n'y en a pas
}  // namespace luno
