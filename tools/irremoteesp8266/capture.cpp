// Record the IR codes IRremoteESP8266's air conditioners send, as captures
// for ir2irlingo.py.
//
// usage: irremoteesp8266_capture list
//        irremoteesp8266_capture REMOTE [RANDOM [SEED]]
//        irremoteesp8266_capture REMOTE all
//
// Prints JSON Lines on standard output: a base setting, every value of every
// feature changed alone, and RANDOM (default 300) random combinations, or
// with "all" every combination. A value whose code is of another length,
// e.g. one that sends a second frame, gets every other value changed alone
// from it too.
//
// A feature of two values whose other value sends the settings' code with
// the same code inserted whatever the settings, a button the library presses
// with the settings (e.g. Coolix's swing, turbo, LED, clean and sleep), is
// KEEP and TOGGLE: TOGGLE sends the settings and presses the button. Only
// one button is pressed with each code.
//
// A remote is one of the protocols IRac sends, with one of its models where
// it has several. Each code is what IRac::sendAc() sends for a state with no
// previous state, as a newly set up device sends it. The features are those
// of IRac's common state: power, mode, temperature (16 to 30 degrees in half
// degrees, Celsius), fan, vertical and horizontal swing, and the options
// quiet, turbo, econo, light, filter, clean, beep and sleep. A value is kept
// when its code differs from the base setting's and from the other values';
// a feature left with one value is dropped.
#include "IRac.h"
#include "IRsend_test.h"
#include "IRutils.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <random>
#include <string>
#include <vector>

Recording recording;

// ---------------------------------------------------------------- remotes

struct Remote {
  std::string name;  ///< e.g. daikin2, fujitsu_ac_arrew4e
  decode_type_t protocol;
  int16_t model;
};

/// The models of the protocols that have several: (model, name)
static std::map<decode_type_t, std::vector<std::pair<int16_t, const char *>>> models() {
  return {
      {decode_type_t::FUJITSU_AC,
       {{ARRAH2E, "arrah2e"},
        {ARDB1, "ardb1"},
        {ARREB1E, "arreb1e"},
        {ARJW2, "arjw2"},
        {ARRY4, "arry4"},
        {ARREW4E, "arrew4e"}}},
      {decode_type_t::GREE, {{YAW1F, "yaw1f"}, {YBOFB, "ybofb"}, {YX1FSF, "yx1fsf"}}},
      {decode_type_t::HAIER_AC176, {{V9014557_A, "v9014557_a"}, {V9014557_B, "v9014557_b"}}},
      {decode_type_t::HITACHI_AC1, {{R_LT0541_HTA_A, "r_lt0541_hta_a"}, {R_LT0541_HTA_B, "r_lt0541_hta_b"}}},
      {decode_type_t::MIRAGE, {{KKG9AC1, "kkg9ac1"}, {KKG29AC1, "kkg29ac1"}}},
      {decode_type_t::PANASONIC_AC,
       {{kPanasonicLke, "lke"},
        {kPanasonicNke, "nke"},
        {kPanasonicDke, "dke"},
        {kPanasonicJke, "jke"},
        {kPanasonicCkp, "ckp"},
        {kPanasonicRkr, "rkr"}}},
      {decode_type_t::SHARP_AC, {{A907, "a907"}, {A705, "a705"}, {A903, "a903"}}},
      {decode_type_t::TCL112AC, {{TAC09CHSD, "tac09chsd"}, {GZ055BE1, "gz055be1"}}},
      {decode_type_t::VOLTAS, {{kVoltasUnknown, "full"}, {kVoltas122LZF, "122lzf"}}},
      {decode_type_t::WHIRLPOOL_AC, {{DG11J13A, "dg11j13a"}, {DG11J191, "dg11j191"}}},
      {decode_type_t::LG,
       {{GE6711AR2853M, "ge6711ar2853m"},
        {AKB75215403, "akb75215403"},
        {AKB74955603, "akb74955603"},
        {AKB73757604, "akb73757604"},
        {LG6711A20083V, "lg6711a20083v"}}},
      {decode_type_t::ARGO, {{SAC_WREM2, "sac_wrem2"}, {SAC_WREM3, "sac_wrem3"}}},
      {decode_type_t::TOSHIBA_AC, {{kToshibaGenericRemote_A, "a"}, {kToshibaGenericRemote_B, "b"}}},
  };
}

static std::string lower(std::string text) {
  for (char &c : text)
    c = (char) tolower((unsigned char) c);
  return text;
}

static std::vector<Remote> remotes() {
  std::vector<Remote> all;
  auto byProtocol = models();
  for (int p = 0; p <= kLastDecodeType; p++) {
    decode_type_t protocol = (decode_type_t) p;
    if (!IRac::isProtocolSupported(protocol))
      continue;
    std::string name = lower(typeToString(protocol).c_str());
    auto found = byProtocol.find(protocol);
    if (found == byProtocol.end()) {
      all.push_back({name, protocol, -1});
      continue;
    }
    for (auto [model, modelName] : found->second)
      all.push_back({name + "_" + modelName, protocol, model});
  }
  return all;
}

// --------------------------------------------------------------- features

struct Value {
  std::string name;
  std::function<void(stdAc::state_t &)> set;
};

struct Feature {
  std::string name;
  std::vector<Value> values;
  size_t base;
  bool toggle = false;  ///< KEEP and TOGGLE: a button pressed after the settings
};

static Feature onOff(const char *name, bool stdAc::state_t::*field) {
  return {name,
          {{"OFF", [field](stdAc::state_t &s) { s.*field = false; }},
           {"ON", [field](stdAc::state_t &s) { s.*field = true; }}},
          0};
}

static std::string number(float value) {
  char text[16];
  snprintf(text, sizeof(text), "%.1f", value);
  std::string s = text;
  if (s.size() > 2 && s.compare(s.size() - 2, 2, ".0") == 0)
    s.resize(s.size() - 2);
  return s;
}

/// Every feature of IRac's state, with every value; effective() leaves out
/// what a remote does not send
static std::vector<Feature> features() {
  std::vector<Feature> fs;
  fs.push_back(
      {"power",
       {{"ON", [](stdAc::state_t &s) { s.power = true; }}, {"OFF", [](stdAc::state_t &s) { s.power = false; }}},
       0});
  using M = stdAc::opmode_t;
  Feature mode{"mode", {}, 1};
  for (auto [m, name] : std::vector<std::pair<M, const char *>>{
           {M::kAuto, "AUTO"}, {M::kCool, "COOL"}, {M::kHeat, "HEAT"}, {M::kDry, "DRY"}, {M::kFan, "FAN"}})
    mode.values.push_back({name, [m](stdAc::state_t &s) { s.mode = m; }});
  fs.push_back(mode);

  Feature temperature{"temperature", {}, 0};
  for (float t = 16; t <= 30.01f; t += 0.5f) {
    if (t == 22)
      temperature.base = temperature.values.size();
    temperature.values.push_back({number(t), [t](stdAc::state_t &s) { s.degrees = t; }});
  }
  fs.push_back(temperature);

  using F = stdAc::fanspeed_t;
  Feature fan{"fan", {}, 0};
  for (auto [f, name] : std::vector<std::pair<F, const char *>>{{F::kAuto, "AUTO"},
                                                                {F::kLow, "LOW"},
                                                                {F::kMedium, "MEDIUM"},
                                                                {F::kHigh, "HIGH"},
                                                                {F::kMin, "MIN"},
                                                                {F::kMediumHigh, "MEDIUM_HIGH"},
                                                                {F::kMax, "MAX"}})
    fan.values.push_back({name, [f](stdAc::state_t &s) { s.fanspeed = f; }});
  fs.push_back(fan);

  using V = stdAc::swingv_t;
  Feature vertical{"vertical", {}, 0};
  for (auto [v, name] : std::vector<std::pair<V, const char *>>{{V::kOff, "OFF"},
                                                                {V::kAuto, "SWING"},
                                                                {V::kHighest, "HIGHEST"},
                                                                {V::kHigh, "HIGH"},
                                                                {V::kUpperMiddle, "UPPER_MIDDLE"},
                                                                {V::kMiddle, "MIDDLE"},
                                                                {V::kLow, "LOW"},
                                                                {V::kLowest, "LOWEST"}})
    vertical.values.push_back({name, [v](stdAc::state_t &s) { s.swingv = v; }});
  fs.push_back(vertical);

  using H = stdAc::swingh_t;
  Feature horizontal{"horizontal", {}, 0};
  for (auto [h, name] : std::vector<std::pair<H, const char *>>{{H::kOff, "OFF"},
                                                                {H::kAuto, "SWING"},
                                                                {H::kLeftMax, "LEFT_MAX"},
                                                                {H::kLeft, "LEFT"},
                                                                {H::kMiddle, "MIDDLE"},
                                                                {H::kRight, "RIGHT"},
                                                                {H::kRightMax, "RIGHT_MAX"},
                                                                {H::kWide, "WIDE"}})
    horizontal.values.push_back({name, [h](stdAc::state_t &s) { s.swingh = h; }});
  fs.push_back(horizontal);

  fs.push_back(onOff("quiet", &stdAc::state_t::quiet));
  fs.push_back(onOff("turbo", &stdAc::state_t::turbo));
  fs.push_back(onOff("econo", &stdAc::state_t::econo));
  fs.push_back(onOff("light", &stdAc::state_t::light));
  fs.push_back(onOff("filter", &stdAc::state_t::filter));
  fs.push_back(onOff("clean", &stdAc::state_t::clean));
  fs.push_back(onOff("beep", &stdAc::state_t::beep));
  fs.push_back(
      {"sleep", {{"OFF", [](stdAc::state_t &s) { s.sleep = -1; }}, {"ON", [](stdAc::state_t &s) { s.sleep = 0; }}}, 0});
  return fs;
}

// ------------------------------------------------------------- capturing

struct Code {
  std::vector<long> durations;
  uint32_t frequency;
  bool operator==(const Code &other) const { return durations == other.durations && frequency == other.frequency; }
};

/// What IRac sends for the chosen values, with no previous state
static Code record(const Remote &remote, const std::vector<Feature> &fs, const std::vector<size_t> &chosen) {
  stdAc::state_t state;
  IRac::initState(&state);
  state.protocol = remote.protocol;
  state.model = remote.model;
  state.power = true;
  state.mode = stdAc::opmode_t::kCool;
  state.degrees = 22;
  state.celsius = true;
  for (size_t i = 0; i < fs.size(); i++)
    fs[i].values[chosen[i]].set(state);
  recording.clear();
  IRac ac(0);
  ac.sendAc(state, nullptr);
  std::vector<long> durations = recording.durations;
  if (!durations.empty() && durations.size() % 2 == 0)
    durations.pop_back();  // the final space is not recorded
  return {durations, recording.frequency ? recording.frequency : 38000};
}

/// Whether a toggle is chosen
static bool toggled(const std::vector<Feature> &fs, const std::vector<size_t> &chosen) {
  for (size_t i = 0; i < fs.size(); i++)
    if (fs[i].toggle && chosen[i] != fs[i].base)
      return true;
  return false;
}

static void capture(const Remote &remote, const std::vector<Feature> &fs, const std::vector<size_t> &chosen) {
  Code code = record(remote, fs, chosen);
  printf("{\"features\": {");
  for (size_t i = 0; i < fs.size(); i++)
    printf("%s\"%s\": \"%s\"", i ? ", " : "", fs[i].name.c_str(), fs[i].values[chosen[i]].name.c_str());
  printf("}, \"frequency\": %u, \"durations\": [", (unsigned) code.frequency);
  for (size_t i = 0; i < code.durations.size(); i++)
    printf("%s%ld", i ? ", " : "", code.durations[i]);
  printf("]}\n");
}

/// The code sent along with the settings' code when the value is chosen,
/// before, after or within it (Midea sends one between its two messages), or
/// nothing when the code is not the settings' code with more inserted
static std::vector<long> extra(const Remote &remote, const std::vector<Feature> &fs, std::vector<size_t> chosen,
                               size_t feature, size_t value) {
  std::vector<long> settings = record(remote, fs, chosen).durations;
  chosen[feature] = value;
  std::vector<long> code = record(remote, fs, chosen).durations;
  if (settings.empty() || code.size() <= settings.size())
    return {};
  size_t added = code.size() - settings.size();
  if (added % 2)
    return {};
  size_t prefix = 0;
  while (prefix < settings.size() && settings[prefix] == code[prefix])
    prefix++;
  // An inserted mark and space start at an even place
  for (size_t at = prefix - prefix % 2;; at -= 2) {
    if (std::equal(settings.begin() + at, settings.end(), code.begin() + at + added))
      return std::vector<long>(code.begin() + at, code.begin() + at + added);
    if (at < 2)
      return {};
  }
}

/// Features of two values whose other value sends the same code along with
/// the settings' code whatever the settings: a button the library presses
/// with the settings, e.g. Coolix's swing or light. They become KEEP (the
/// base) and TOGGLE, as irlingo's other remotes name such buttons.
static void markToggles(const Remote &remote, std::vector<Feature> &fs) {
  std::vector<size_t> base;
  for (const Feature &f : fs)
    base.push_back(f.base);
  // Other settings to compare with: each other value of mode and temperature
  std::vector<std::vector<size_t>> others;
  for (size_t i = 0; i < fs.size(); i++)
    if (fs[i].name == "mode" || fs[i].name == "temperature")
      for (size_t v = 0; v < fs[i].values.size(); v++)
        if (v != fs[i].base) {
          std::vector<size_t> chosen = base;
          chosen[i] = v;
          others.push_back(chosen);
        }
  for (size_t i = 0; i < fs.size(); i++) {
    if (fs[i].values.size() != 2 || fs[i].name == "power" || fs[i].name == "mode")
      continue;
    size_t value = 1 - fs[i].base;
    std::vector<long> button = extra(remote, fs, base, i, value);
    bool same = !button.empty();
    for (size_t o = 0; same && o < others.size(); o++)
      same = extra(remote, fs, others[o], i, value) == button;
    if (!same)
      continue;
    fs[i].toggle = true;
    fs[i].values[fs[i].base].name = "KEEP";
    fs[i].values[value].name = "TOGGLE";
  }
}

/// The features without the values that change nothing: a value is kept
/// when its code, changed alone, differs from the base code and from the
/// values kept before it. Temperatures the remote rounds or clamps keep the
/// one nearest the base, e.g. 16 of 16 and 16.5 when 16.5 is sent as 16.
/// A feature left with one value is dropped; a swing of only OFF and SWING
/// becomes FIXED and SWING.
static std::vector<Feature> effective(const Remote &remote, const std::vector<Feature> &fs) {
  std::vector<size_t> base;
  for (const Feature &f : fs)
    base.push_back(f.base);
  Code baseCode = record(remote, fs, base);
  std::vector<Feature> kept;
  for (size_t i = 0; i < fs.size(); i++) {
    std::vector<std::pair<size_t, Code>> distinct;  // (value, code)
    std::vector<size_t> order(fs[i].values.size());
    for (size_t v = 0; v < order.size(); v++)
      order[v] = v;
    if (fs[i].name == "temperature")  // nearest the base first
      std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) {
        return std::abs((long) a - (long) fs[i].base) < std::abs((long) b - (long) fs[i].base);
      });
    for (size_t v : order) {
      std::vector<size_t> chosen = base;
      chosen[i] = v;
      Code code = v == fs[i].base ? baseCode : record(remote, fs, chosen);
      bool known = false;
      for (auto &d : distinct)
        known = known || d.second == code;
      if (!known)
        distinct.push_back({v, code});
    }
    std::sort(distinct.begin(), distinct.end(), [](auto &a, auto &b) { return a.first < b.first; });
    Feature f{fs[i].name, {}, 0};
    for (auto &d : distinct) {
      if (d.first == fs[i].base)
        f.base = f.values.size();
      f.values.push_back(fs[i].values[d.first]);
    }
    if (f.values.size() == 2 && f.values[0].name == "OFF" && f.values[1].name == "SWING")
      f.values[0].name = "FIXED";
    if (f.values.size() > 1)
      kept.push_back(f);
  }
  markToggles(remote, kept);
  return kept;
}

int main(int argc, char *argv[]) {
  if (argc < 2) {
    fprintf(stderr, "usage: %s list | REMOTE [RANDOM [SEED]] | REMOTE all\n", argv[0]);
    return 2;
  }
  std::vector<Remote> all_remotes = remotes();
  if (strcmp(argv[1], "list") == 0) {
    for (const Remote &r : all_remotes)
      printf("%s\n", r.name.c_str());
    return 0;
  }
  const Remote *remote = nullptr;
  for (const Remote &r : all_remotes)
    if (r.name == argv[1])
      remote = &r;
  if (remote == nullptr) {
    fprintf(stderr, "Unknown remote %s, see: %s list\n", argv[1], argv[0]);
    return 2;
  }
  bool all = argc > 2 && strcmp(argv[2], "all") == 0;
  int randomCount = argc > 2 && !all ? atoi(argv[2]) : 300;
  unsigned seed = argc > 3 ? atoi(argv[3]) : 1;

  std::vector<Feature> fs = effective(*remote, features());
  std::vector<size_t> base;
  for (const Feature &f : fs)
    base.push_back(f.base);
  capture(*remote, fs, base);
  size_t baseLength = record(*remote, fs, base).durations.size();
  std::vector<std::vector<size_t>> others;  // values sending a code of another length
  for (size_t i = 0; i < fs.size(); i++)
    for (size_t v = 0; v < fs[i].values.size(); v++)
      if (v != fs[i].base) {
        std::vector<size_t> chosen = base;
        chosen[i] = v;
        capture(*remote, fs, chosen);
        if (record(*remote, fs, chosen).durations.size() != baseLength)
          others.push_back(chosen);
      }
  // From each of those, every other value changed alone: ir2irlingo derives
  // the codes of each length from the changes of one feature
  for (const std::vector<size_t> &from : others)
    for (size_t i = 0; i < fs.size(); i++)
      for (size_t v = 0; v < fs[i].values.size(); v++)
        if (v != from[i] && from[i] == fs[i].base && !(fs[i].toggle && toggled(fs, from))) {
          std::vector<size_t> chosen = from;
          chosen[i] = v;
          capture(*remote, fs, chosen);
        }
  if (all) {
    std::vector<size_t> chosen(fs.size(), 0);
    while (true) {
      size_t buttons = 0;
      for (size_t i = 0; i < fs.size(); i++)
        buttons += fs[i].toggle && chosen[i] != fs[i].base;
      if (buttons <= 1)
        capture(*remote, fs, chosen);
      size_t i = 0;
      while (i < fs.size() && ++chosen[i] == fs[i].values.size())
        chosen[i++] = 0;
      if (i == fs.size())
        break;
    }
    return 0;
  }
  std::mt19937 rng(seed);
  for (int n = 0; n < randomCount; n++) {
    std::vector<size_t> chosen;
    for (const Feature &f : fs)
      chosen.push_back(std::uniform_int_distribution<size_t>(0, f.values.size() - 1)(rng));
    // One button at a time: the others are KEEP
    std::vector<size_t> pressed;
    for (size_t i = 0; i < fs.size(); i++)
      if (fs[i].toggle && chosen[i] != fs[i].base)
        pressed.push_back(i);
    if (pressed.size() > 1) {
      size_t keep = pressed[std::uniform_int_distribution<size_t>(0, pressed.size() - 1)(rng)];
      for (size_t i : pressed)
        if (i != keep)
          chosen[i] = fs[i].base;
    }
    capture(*remote, fs, chosen);
  }
  return 0;
}
