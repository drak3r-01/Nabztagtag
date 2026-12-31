// Les sons : WAV, MP3 et MIDI vers le haut-parleur, micro vers le serveur.
#pragma once
#include <atomic>
#include <memory>

#include "net.h"

namespace luno {

// Le haut-parleur, fourni par la carte. `write` attend qu'il y ait de la place.
struct Speaker {
  virtual ~Speaker() = default;
  virtual void start(int rate) = 0;
  virtual void write(const int16_t* samples, int n) = 0;
  virtual void stop() = 0;
};

// D'où viennent les octets d'un son. `read` rend 0 à la fin.
using Source = std::function<int(char* into, int size)>;
// Où vont les échantillons décodés ; rend faux pour s'arrêter.
using Output = std::function<bool(const int16_t* samples, int n, int rate)>;

// Reconnaît le format aux premiers octets. Faux si ce n'est pas un son connu.
bool decode(const Source& source, const Output& output);

struct Note {
  int hertz, ms;  // 0 Hz : un silence
};
string melody(const std::vector<Note>& notes);  // un petit WAV

// Joue un son à la fois, dans sa propre tâche.
class Player {
 public:
  explicit Player(Speaker* speaker) : speaker(speaker) {}
  void play(const string& sound);                    // un son déjà en mémoire
  void stream(const Host& host, const string& path);  // un son qui arrive du réseau
  void stop();
  bool busy() const { return job && !job->over; }
  bool failed() const { return job && job->over && job->failed; }
  int bytes() const { return job ? int(job->taken) : 0; }  // octets lus du son en cours
  float level() const { return busy() ? loudness.load() : 0; }
  std::atomic<int> volume{60};  // 0 à 100

 private:
  struct Job {
    std::atomic<bool> stop{false}, over{false}, failed{false};
    std::atomic<int> taken{0};
  };
  void start(std::function<bool(const Source&, Job&)> feed);
  void run(std::shared_ptr<Job> job, const Source& source);
  Speaker* speaker;
  std::shared_ptr<Job> job;
  std::atomic<float> loudness{0};
};

// Ce que dit le micro, compressé comme le serveur l'attend : 8 kHz, IMA ADPCM.
const int VOICE_RATE = 8000;

class Recorder {
 public:
  void add(const int16_t* samples, int n);  // à 8 kHz
  string finish();                          // le fichier WAV entier

 private:
  void block();
  std::vector<int16_t> waiting;
  string data;
  int index = 0;
};

}  // namespace luno
