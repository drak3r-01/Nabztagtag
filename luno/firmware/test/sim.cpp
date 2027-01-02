// Un Luno sur PC, branché au vrai serveur. Il obéit à ce qu'on tape :
//   clic, double, long, gauche 5, droite 12, puce 04a1b2c3
// et écrit chaque changement d'état. essai.py s'en sert.
#include <cmath>
#include <iostream>

#include "pc.h"
using namespace luno;

int main(int argc, char** argv) {
  if (argc < 2) return printf("sim adresse[:port] [mac]\n"), 1;
  FakeSpeaker speaker;
  Brain* brain = nullptr;
  std::atomic<bool> listening{false};
  Parts parts{true, true, [&](bool on) { listening = on; }};
  brain = new Brain(&speaker, parts);
  std::thread([&] {  // le micro entend un ton
    for (int i = 0;; pause(20))
      if (listening) {
        int16_t s[160];
        for (int16_t& v : s) v = 8000 * sin(i++ * 0.25);
        brain->heard(s, 160);
      }
  }).detach();
  brain->link.describe("net_ip", "127.0.0.1");
  brain->link.describe("model", "luno");
  brain->begin(argv[1], argc > 2 ? argv[2] : "02000000c0de");

  std::mutex mutex;
  std::deque<string> orders;
  std::thread([&] {
    for (string line; std::getline(std::cin, line);) {
      std::lock_guard<std::mutex> lock(mutex);
      orders.push_back(line);
    }
    exit(0);
  }).detach();

  FakeEars ears;
  std::deque<std::pair<bool, uint32_t>> finger;
  uint32_t change = now();
  bool down = false;
  string before;
  for (;; pause(10)) {
    {
      std::lock_guard<std::mutex> lock(mutex);
      while (!orders.empty()) {
        string o = orders.front(), verb = o.substr(0, o.find(' ')), rest = o.size() > verb.size() ? o.substr(verb.size() + 1) : "";
        orders.pop_front();
        if (verb == "clic") finger = {{true, 100}, {false, 50}};
        if (verb == "double") finger = {{true, 100}, {false, 100}, {true, 100}, {false, 50}};
        if (verb == "long") finger = {{true, 3000}, {false, 50}};
        if (verb == "gauche") ears.angle[LEFT] = number(rest) / float(HOLES);
        if (verb == "droite") ears.angle[RIGHT] = number(rest) / float(HOLES);
        if (verb == "puce") brain->tag(rest);
      }
    }
    if (!finger.empty() && past(change)) down = finger.front().first, change = now() + finger.front().second, finger.pop_front();
    ears.tick(brain->ears);
    brain->tick(down, ears.angle);
    Strip s = brain->strip();
    limit(s, 100, 500);
    int lit = 0;
    for (Rgb c : s) lit += c.r + c.g + c.b > 30;
    static const char* moods[] = {"calme", "content", "écoute", "parle", "réfléchit", "dort", "surpris", "triste"};
    string state = string(brain->link.online() ? "en ligne" : "hors ligne") + ", " + moods[int(brain->eyes.mood)] + ", " + (speaker.on ? "son " + std::to_string(speaker.rate) + " Hz" : "silence") +
                   ", oreilles " + (brain->ears.moving() ? "en mouvement" : std::to_string(brain->ears.position(LEFT)) + " " + std::to_string(brain->ears.position(RIGHT))) + (lit ? "" : ", éteint");
    if (state != before) printf("état: %s\n", state.c_str()), fflush(stdout);
    before = state;
  }
}
