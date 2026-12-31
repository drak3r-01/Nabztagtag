#include "nfc.h"

namespace luno {

string nfcCommand(const string& bytes) {
  uint8_t n = bytes.size() + 1, sum = 0xD4;
  string f{0, 0, char(0xFF), char(n), char(-n), char(0xD4)};
  for (char c : bytes) f += c, sum += c;
  f += char(-sum);
  return f += char(0);
}

bool nfcAnswer(const string& raw, uint8_t code, string& data) {
  size_t a = raw.find(string("\x00\xFF", 2));
  if (a == string::npos || a + 4 > raw.size()) return false;
  a += 2;
  uint8_t n = raw[a], sum = 0;
  if (uint8_t(n + raw[a + 1]) || n < 2 || a + 3 + n > raw.size()) return false;
  for (int i = 0; i <= n; i++) sum += raw[a + 2 + i];
  if (sum || uint8_t(raw[a + 2]) != 0xD5 || uint8_t(raw[a + 3]) != code + 1) return false;
  data = raw.substr(a + 4, n - 2);
  return true;
}

string nfcTag(const string& d) {
  if (d.size() < 6 || d[0] != 1) return "";
  size_t n = uint8_t(d[5]);
  if (n < 4 || n > 10 || d.size() < 6 + n) return "";
  string hex;
  for (size_t i = 0; i < n; i++)
    for (int v : {uint8_t(d[6 + i]) >> 4, d[6 + i] & 15}) hex += "0123456789abcdef"[v];
  return hex;
}

}  // namespace luno
