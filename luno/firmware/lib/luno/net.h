// Le réseau, avec les « sockets » que l'ESP32 et Linux ont en commun.
#pragma once
#include <memory>

#include "base.h"

namespace luno {

class Conn {
 public:
  ~Conn() { close(); }
  bool open(const string& host, int port, int timeoutMs = 8000);
  // Le nombre d'octets lus, 0 si rien n'est venu à temps, -1 si c'est fini.
  int read(char* into, int size, int timeoutMs);
  bool write(const string& data);
  void close();
  bool isOpen() const { return fd >= 0; }

 private:
  int fd = -1;
};

// Un serveur : "192.168.1.20" ou "192.168.1.20:8080".
struct Host {
  string name;
  int port = 80;
  explicit Host(const string& text = "");
};

// Une réponse HTTP qu'on lit au fur et à mesure.
class Http {
 public:
  // `path` sans la première barre. Avec `body`, c'est un POST.
  bool open(const Host& host, const string& path, const string* body = nullptr);
  int read(char* into, int size, int timeoutMs);
  void close() { conn.close(); }

 private:
  Conn conn;
  string early;     // début du corps, reçu avec l'en-tête
  int64_t left = -1;  // octets restants, -1 si le serveur ne l'a pas dit
};

// Tout lire en arrière-plan, sans figer le lapin.
class Fetch {
 public:
  Fetch(const Host& host, const string& path, string body = "", size_t limit = 1 << 20);
  bool done() const;
  bool ok() const;
  const string& data() const;

 private:
  struct State;
  std::shared_ptr<State> state;
};

}  // namespace luno
