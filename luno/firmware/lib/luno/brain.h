// Ce que Luno fait, et quand : il réunit tout le reste.
#pragma once
#include "audio.h"
#include "dance.h"
#include "eyes.h"
#include "frame.h"
#include "link.h"

namespace luno {

// La tête : un clic, deux clics, ou un appui long.
class Touch {
 public:
  enum Press { NONE, CLICK, DOUBLE, LONG };
  Press tick(bool down);

 private:
  bool was = false, spent = false;
  int count = 0;
  uint32_t since = 0;
};

struct Parts {  // ce qui est monté sur ce lapin
  bool speaker = false, mic = false;
  std::function<void(bool on)> listen;  // ouvre ou ferme le micro ; il appelle Brain::heard
};

class Brain {
 public:
  Brain(Speaker* speaker, Parts parts);
  void begin(const string& server, const string& mac);

  // À appeler toutes les 10 ms environ.
  void tick(bool touch, const float earAngles[2]);
  Strip strip() const;

  void tag(const string& hex);                 // une puce posée sur sa tête
  void someone(bool here);                     // le détecteur de présence
  void heard(const int16_t* samples, int n);   // le micro, à 8 kHz, depuis une autre tâche

  Ears ears;
  Lights lights;
  Eyes eyes;
  Player player;
  Link link;
  bool asleep() const { return sleeping; }
  bool recording() const { return state == RECORD; }

 private:
  enum State { IDLE, LOAD, RUN, SOUND, SOUND_WAIT, DANCE, DELAY, RECORD, ASK } state = IDLE;
  void receive(const string& frame);
  void ambient(const string& data);
  void sleep(bool on);
  void run(std::vector<Command> commands);
  void step();
  void finish();   // la fin d'un programme
  void halt();     // arrête sons et danses
  void rest();     // les oreilles à leur place
  void askNext(const string& event);
  void press(Touch::Press p);
  void face();
  bool stretching = false;

  Parts parts;
  Touch head;
  Dance dance;
  std::deque<Packet> queue;
  std::vector<Command> program;
  size_t at = 0;
  std::map<string, std::unique_ptr<Fetch>> sounds;
  std::unique_ptr<Fetch> answer, upload;
  bool interactive = false, sleeping = false, streaming = false, present = false;
  int mask = 0, own[2] = {0, 0};  // où sont les oreilles au repos
  bool canRecord = true, joy = false, known[2] = {};
  uint32_t until = 0, nextStretch = 0, joyUntil = 0, left = 0, tagAt = 0;
  string lastTag;
  std::mutex voice;
  Recorder recorder;
  std::atomic<int> samples{0};
};

}  // namespace luno
