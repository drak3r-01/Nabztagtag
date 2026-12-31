#include "frame.h"

namespace luno {

bool readFrame(const string& raw, std::vector<Block>& blocks) {
  auto at = [&](size_t i) { return uint32_t(uint8_t(raw[i])); };
  if (raw.empty() || at(0) != 0x7F) return false;
  size_t i = 1;
  while (i < raw.size() && at(i) != 0xFF) {
    if (i + 4 > raw.size()) return false;
    size_t n = at(i + 1) << 16 | at(i + 2) << 8 | at(i + 3);
    if (n > raw.size() - i - 4) return false;
    blocks.push_back({uint8_t(at(i)), raw.substr(i + 4, n)});
    i += 4 + n;
  }
  return i < raw.size();
}

std::vector<Command> readProgram(const string& data) {
  std::vector<Command> program;
  uint8_t key = 0x47;
  string line;
  for (size_t i = 1; i < data.size(); i++) {
    uint8_t c = uint8_t(uint8_t(data[i]) - 47) * key;
    key = 2 * c + 1;
    if (c != '\n') {
      line += char(c);
      continue;
    }
    size_t space = line.find(' ');
    if (!line.empty()) program.push_back({line.substr(0, space), space == string::npos ? "" : line.substr(space + 1)});
    line.clear();
  }
  return program;
}

}  // namespace luno
