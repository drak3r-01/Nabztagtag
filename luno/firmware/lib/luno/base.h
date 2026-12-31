// Ce que tout le programme partage : horloge, tâches, texte.
// Rien ici ne dépend de l'ESP32 : les mêmes fichiers tournent sur un PC pour les essais.
#pragma once
#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace luno {

using std::string;

// Fournis par la carte (src/) ou par le PC (test/).
uint32_t now();  // millisecondes, repasse par zéro au bout de 49 jours
void pause(uint32_t ms);
void spawn(const char* name, int stack, std::function<void()> work);
void say(const string& line);  // journal
uint32_t dice();               // hasard

inline bool past(uint32_t t) { return int32_t(now() - t) >= 0; }
inline int pick(int n) { return int(dice() % uint32_t(n)); }

string base64(const string& raw);
string unbase64(const string& text);
bool starts(const string& s, const char* head);
// Le texte entre `open` et `close`, ou vide.
string between(const string& s, const string& open, const string& close, size_t from = 0);
// La valeur d'un attribut XML, entre guillemets simples ou doubles.
string attribute(const string& tag, const string& name);
string escape(const string& text);  // XML et HTML
int number(const string& s, int otherwise = 0);

struct Rgb {
  uint8_t r = 0, g = 0, b = 0;
  bool operator==(const Rgb& o) const { return r == o.r && g == o.g && b == o.b; }
};
inline Rgb scale(Rgb c, float k) {
  if (k < 0) k = 0;
  if (k > 1) k = 1;
  return {uint8_t(c.r * k), uint8_t(c.g * k), uint8_t(c.b * k)};
}

}  // namespace luno
