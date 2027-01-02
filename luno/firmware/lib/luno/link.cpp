#include "link.h"

#include <algorithm>

namespace luno {

const char* PLATFORM = "net.violet.platform@xmpp.objects.violet.net/services";

string nextStanza(string& b) {
  for (;;) {
    size_t a = b.find('<');
    b.erase(0, a == string::npos ? b.size() : a);
    size_t end = b.find('>');
    if (end == string::npos) return "";
    string head = b.substr(0, end + 1), out;
    if (starts(head, "<?")) {
      b.erase(0, end + 1);
      continue;
    }
    size_t stop = end + 1;
    if (!starts(head, "<stream:stream") && !starts(head, "</") && head[head.size() - 2] != '/') {
      string close = "</" + head.substr(1, head.find_first_of(" />\t\r\n") - 1) + ">";
      stop = b.find(close);
      if (stop == string::npos) return "";
      stop += close.size();
    }
    out = b.substr(0, stop);
    b.erase(0, stop);
    return out;
  }
}

void Link::start(const string& address, const string& mac) {
  server = Host(address);
  id = mac;
  spawn("serveur", 8192, [this] {
    for (int wait = 2;;) {
      uint32_t began = now();
      live();
      ready = false;
      {
        std::lock_guard<std::mutex> lock(writing);
        conn.close();
      }
      if (now() - began > 60000) wait = 2;
      say("serveur perdu, nouvel essai dans " + std::to_string(wait) + " s");
      pause(wait * 1000 + pick(1000));
      wait = std::min(wait * 2, 60);
    }
  });
}

void Link::send(const string& text) {
  std::lock_guard<std::mutex> lock(writing);
  if (!conn.write(text)) say("envoi impossible");
}

void Link::live() {
  if (server.name.empty()) return;
  Fetch where(server, "vl/locate.jsp?sn=" + id);
  while (!where.done()) pause(50);
  if (!where.ok()) return say("pas de réponse de " + server.name);
  domain = between(where.data(), "xmpp_domain ", "\n");
  if (domain.empty()) domain = server.name;
  if (!conn.open(server.name, 5222)) return say("port 5222 fermé sur " + server.name);

  string buffer;
  char chunk[1024];
  uint32_t heard = now();
  auto read = [&] {
    int n = conn.read(chunk, sizeof chunk, 500);
    if (n > 0) heard = now(), buffer.append(chunk, n);
    // Le serveur parle au moins toutes les 45 s.
    return n >= 0 && !past(heard + 150000) && buffer.size() < (128 << 10);
  };
  auto ask = [&](const string& text, const char* want) {
    send(text);
    for (uint32_t end = now() + 15000; !past(end);) {
      size_t at = buffer.find(want);
      if (at != string::npos) {
        buffer.erase(0, at + string(want).size());
        return true;
      }
      if (!read()) break;
    }
    return false;
  };
  string stream = "<stream:stream to='" + domain + "' xmlns='jabber:client' xmlns:stream='http://etherx.jabber.org/streams' version='1.0'>";
  bool ok = ask(stream, "</stream:features>") &&
            ask("<auth xmlns='urn:ietf:params:xml:ns:xmpp-sasl' mechanism='DIGEST-MD5'/>", "</challenge>") &&
            ask("<response xmlns='urn:ietf:params:xml:ns:xmpp-sasl'>" + base64("username=\"" + id + "\",realm=\"" + domain + "\"") + "</response>", "<success") &&
            ask(stream, "</stream:features>") &&
            ask("<iq from='" + id + "@" + domain + "/' type='set' id='1'><bind xmlns='urn:ietf:params:xml:ns:xmpp-bind'><resource>idle</resource></bind></iq>", "</iq>");
  if (!ok) return say("le serveur n'a pas accepté la connexion");
  send("<iq from='" + me() + "' to='" + PLATFORM + "' type='get' id='2'><query xmlns='violet:iq:sources'><packet xmlns='violet:packet' format='1.0'/></query></iq><presence from='" + me() + "' id='3'></presence>");
  ready = true;
  say("connecté à " + server.name);
  while (read())
    for (string stanza; !(stanza = nextStanza(buffer)).empty();)
      if (!handle(stanza)) return;
}

bool Link::handle(const string& stanza) {
  if (starts(stanza, "</stream")) return false;
  string head = stanza.substr(0, stanza.find('>') + 1);
  size_t at = stanza.find("<packet");
  if (at != string::npos) {
    string tag = stanza.substr(at, stanza.find('>', at) - at + 1), to = attribute(head, "to");
    int ttl = number(attribute(tag, "ttl"));
    Packet p{unbase64(between(stanza, ">", "</packet>", at)), !(to.size() > 5 && to.compare(to.size() - 5, 5, "/idle") == 0) || starts(head, "<iq"),
             ttl > 0 && ttl < 86400 ? now() + ttl * 1000u : 0};
    std::lock_guard<std::mutex> lock(reading);
    if (packets.size() < 20) packets.push_back(p);
    return true;
  }
  if (starts(head, "<iq") && attribute(head, "type") == "set" && stanza.find("<command") != string::npos) {
    string node = attribute(stanza.substr(stanza.find("<command")), "node"), fields;
    {
      std::lock_guard<std::mutex> lock(reading);
      for (auto& f : facts) fields += "<field var='" + f.first + "'><value>" + escape(f.second) + "</value></field>";
    }
    send("<iq from='" + me() + "' to='" + PLATFORM + "' type='result' id='" + escape(attribute(head, "id")) + "'><command xmlns='http://jabber.org/protocol/commands' node='" + escape(node) +
         "' status='completed'><x xmlns='jabber:x:data' type='result'>" + fields + "</x></command></iq>");
  }
  return true;
}

bool Link::next(Packet& packet) {
  std::lock_guard<std::mutex> lock(reading);
  if (packets.empty()) return false;
  packet = packets.front();
  packets.pop_front();
  return true;
}

void Link::describe(const string& name, const string& value) {
  std::lock_guard<std::mutex> lock(reading);
  facts[name] = value;
}

void Link::click(int count) {
  if (ready) send("<message from='" + me() + "' to='" + PLATFORM + "' id='c'><button xmlns='violet:nabaztag:button'><clic>" + std::to_string(count) + "</clic></button></message>");
}

void Link::ears(int left, int right) {
  if (ready) send("<message from='" + me() + "' to='" + PLATFORM + "' id='e'><ears xmlns='violet:nabaztag:ears'><left>" + std::to_string(left) + "</left><right>" + std::to_string(right) + "</right></ears></message>");
}

}  // namespace luno
