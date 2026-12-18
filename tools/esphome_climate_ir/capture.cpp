// Record the IR codes ESPHome's IR climate platforms send, as captures for
// ir2irlingo.py.
//
// usage: esphome_climate_ir_capture list
//        esphome_climate_ir_capture PLATFORM [RANDOM [SEED]]
//        esphome_climate_ir_capture PLATFORM all
//
// Prints JSON Lines on standard output: a base setting, every value of every
// feature changed alone, and RANDOM (default 300) random combinations, or
// with "all" every combination.
//
// Each code is what the platform sends when Home Assistant sets the climate
// entity to that state: the platform's control() is called with the mode,
// the target temperature, the fan mode and, where the platform has one, the
// swing mode, on a fresh entity. power OFF is ESPHome's mode OFF, with the
// other settings as they are.
#include "coolix/coolix.h"
#include "delonghi/delonghi.h"
#include "remko_ar715/remko_ar715.h"

#include <cstdio>
#include <cstring>
#include <functional>
#include <memory>
#include <random>
#include <string>
#include <vector>

using namespace esphome;
using climate::ClimateCall;

struct Value {
  std::string name;
  std::function<void(ClimateCall &)> set;
};

struct Feature {
  std::string name;
  std::vector<Value> values;
  size_t base;
};

struct Platform {
  const char *name;
  std::function<std::unique_ptr<climate_ir::ClimateIR>()> create;
  std::vector<Feature> features;
};

// ------------------------------------------------------------- features

static Feature power() {
  // OFF is applied after the mode, see capture()
  return {
      "power", {{"ON", [](ClimateCall &) {}}, {"OFF", [](ClimateCall &c) { c.mode = climate::CLIMATE_MODE_OFF; }}}, 0};
}

static Value mode(const char *name, climate::ClimateMode m) {
  return {name, [m](ClimateCall &c) { c.mode = m; }};
}

static Feature fan() {
  auto value = [](const char *name, climate::ClimateFanMode f) {
    return Value{name, [f](ClimateCall &c) { c.fan_mode = f; }};
  };
  return {"fan",
          {value("AUTO", climate::CLIMATE_FAN_AUTO), value("LOW", climate::CLIMATE_FAN_LOW),
           value("MEDIUM", climate::CLIMATE_FAN_MEDIUM), value("HIGH", climate::CLIMATE_FAN_HIGH)},
          0};
}

static Feature temperature(int low, int high, int base) {
  Feature f{"temperature", {}, 0};
  for (int t = low; t <= high; t++) {
    if (t == base)
      f.base = f.values.size();
    f.values.push_back({std::to_string(t), [t](ClimateCall &c) { c.target_temperature = (float) t; }});
  }
  return f;
}

static const climate::ClimateMode AUTO = climate::CLIMATE_MODE_HEAT_COOL;

static std::vector<Platform> platforms() {
  return {
      {"coolix",
       [] { return std::make_unique<coolix::CoolixClimate>(); },
       {power(),
        {"mode",
         {mode("AUTO", AUTO), mode("HEAT", climate::CLIMATE_MODE_HEAT), mode("COOL", climate::CLIMATE_MODE_COOL),
          mode("DRY", climate::CLIMATE_MODE_DRY), mode("FAN", climate::CLIMATE_MODE_FAN_ONLY)},
         2},
        fan(),
        temperature(coolix::COOLIX_TEMP_MIN, coolix::COOLIX_TEMP_MAX, 22),
        // The remote's swing button: a code of its own, which toggles the swing
        {"swing",
         {{"KEEP", [](ClimateCall &) {}},
          {"TOGGLE", [](ClimateCall &c) { c.swing_mode = climate::CLIMATE_SWING_VERTICAL; }}},
         0}}},
      {"delonghi",
       [] { return std::make_unique<delonghi::DelonghiClimate>(); },
       {power(),
        {"mode",
         {mode("AUTO", AUTO), mode("HEAT", climate::CLIMATE_MODE_HEAT), mode("COOL", climate::CLIMATE_MODE_COOL),
          mode("DRY", climate::CLIMATE_MODE_DRY), mode("FAN", climate::CLIMATE_MODE_FAN_ONLY)},
         2},
        fan(),
        temperature(delonghi::DELONGHI_TEMP_MIN, delonghi::DELONGHI_TEMP_MAX, 22)}},
      {"remko_ar715",
       [] { return std::make_unique<remko_ar715::RemkoAr715Climate>(); },
       {power(),
        {"mode",
         {mode("COOL", climate::CLIMATE_MODE_COOL), mode("DRY", climate::CLIMATE_MODE_DRY),
          mode("FAN", climate::CLIMATE_MODE_FAN_ONLY)},
         0},
        fan(),
        temperature((int) remko_ar715::TEMP_MIN, (int) remko_ar715::TEMP_MAX, 22),
        {"vertical",
         {{"FIXED", [](ClimateCall &c) { c.swing_mode = climate::CLIMATE_SWING_OFF; }},
          {"SWING", [](ClimateCall &c) { c.swing_mode = climate::CLIMATE_SWING_VERTICAL; }}},
         0}}},
  };
}

// ------------------------------------------------------------- recording

static void capture(const Platform &platform, const std::vector<size_t> &chosen) {
  ClimateCall call;
  // power last, so that OFF replaces the mode
  for (size_t i = platform.features.size(); i-- > 0;)
    platform.features[i].values[chosen[i]].set(call);

  remote_base::RemoteTransmitterBase transmitter;
  std::unique_ptr<climate_ir::ClimateIR> entity = platform.create();
  entity->set_transmitter(&transmitter);
  entity->control(call);

  // Marks and spaces alternate: join neighbours of one kind, drop empty ones
  std::vector<long> durations;
  for (int32_t t : transmitter.sent) {
    bool isMark = t > 0;
    long length = isMark ? t : -(long) t;
    if (length == 0 || (durations.empty() && !isMark))
      continue;
    if (!durations.empty() && (durations.size() % 2 == 1) == isMark)
      durations.back() += length;
    else
      durations.push_back(length);
  }
  if (!durations.empty() && durations.size() % 2 == 0)
    durations.pop_back();  // the final space is not recorded

  printf("{\"features\": {");
  for (size_t i = 0; i < platform.features.size(); i++)
    printf("%s\"%s\": \"%s\"", i ? ", " : "", platform.features[i].name.c_str(),
           platform.features[i].values[chosen[i]].name.c_str());
  printf("}, \"frequency\": %u, \"durations\": [", (unsigned) transmitter.frequency);
  for (size_t i = 0; i < durations.size(); i++)
    printf("%s%ld", i ? ", " : "", durations[i]);
  printf("]}\n");
}

int main(int argc, char *argv[]) {
  if (argc < 2) {
    fprintf(stderr, "usage: %s list | PLATFORM [RANDOM [SEED]] | PLATFORM all\n", argv[0]);
    return 2;
  }
  std::vector<Platform> all_platforms = platforms();
  if (strcmp(argv[1], "list") == 0) {
    for (const Platform &p : all_platforms)
      printf("%s\n", p.name);
    return 0;
  }
  const Platform *platform = nullptr;
  for (const Platform &p : all_platforms)
    if (strcmp(p.name, argv[1]) == 0)
      platform = &p;
  if (platform == nullptr) {
    fprintf(stderr, "Unknown platform %s, see: %s list\n", argv[1], argv[0]);
    return 2;
  }
  bool all = argc > 2 && strcmp(argv[2], "all") == 0;
  int randomCount = argc > 2 && !all ? atoi(argv[2]) : 300;
  unsigned seed = argc > 3 ? atoi(argv[3]) : 1;
  const std::vector<Feature> &fs = platform->features;

  std::vector<size_t> base;
  for (const Feature &f : fs)
    base.push_back(f.base);
  capture(*platform, base);
  for (size_t i = 0; i < fs.size(); i++)
    for (size_t v = 0; v < fs[i].values.size(); v++)
      if (v != fs[i].base) {
        std::vector<size_t> chosen = base;
        chosen[i] = v;
        capture(*platform, chosen);
      }
  if (all) {
    std::vector<size_t> chosen(fs.size(), 0);
    while (true) {
      capture(*platform, chosen);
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
    capture(*platform, chosen);
  }
  return 0;
}
