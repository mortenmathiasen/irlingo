// Record the IR codes ESPHome's IR climate platforms send, as captures for
// ir2irlingo.py.
//
// usage: esphome_climate_ir_capture list
//        esphome_climate_ir_capture REMOTE [RANDOM [SEED]]
//        esphome_climate_ir_capture REMOTE all
//
// Prints JSON Lines on standard output: a base setting, every value of every
// feature changed alone, and RANDOM (default 300) random combinations, or
// with "all" every combination.
//
// Each code is what the platform sends when Home Assistant sets its climate
// entity to that state: a fresh entity is set up, then a climate call with
// the mode, target temperature, fan mode, swing mode and preset is performed,
// as ESPHome performs Home Assistant's calls. The features come from the
// entity's traits: power (OFF is the mode OFF), mode, fan, temperature,
// swing and preset, each where the platform has more than one value.
#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/climate/climate.h"
#include "esphome/components/climate_ir/climate_ir.h"
#include "esphome/components/remote_base/remote_base.h"
#include "esphome/core/application.h"
#include "esphome/core/helpers.h"
#include "esphome/core/preferences.h"

#include "airton/airton.h"
#include "ballu/ballu.h"
#include "coolix/coolix.h"
#include "daikin/daikin.h"
#include "daikin_arc/daikin_arc.h"
#include "daikin_brc/daikin_brc.h"
#include "delonghi/delonghi.h"
#include "emmeti/emmeti.h"
#include "friedrich/friedrich.h"
#include "fujitsu_general/fujitsu_general.h"
#include "gree/gree.h"
#include "hitachi_ac344/hitachi_ac344.h"
#include "hitachi_ac424/hitachi_ac424.h"
#include "islandaire/islandaire.h"
#include "midea_ir/midea_ir.h"
#include "mistral_ir/mistral_ir.h"
#include "mitsubishi/mitsubishi.h"
#include "noblex/noblex.h"
#include "panasonic_ir/panasonic_ir.h"
#include "pd_pioneer_ir/pd_pioneer_ir.h"
#include "remko_ar715/remko_ar715.h"
#include "samsung/samsung.h"
#include "siemens_ira211/siemens_ira211.h"
#include "toshiba/ras_25j2kvsg_nd.h"
#include "toshiba/toshiba.h"
#include "whynter/whynter.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <memory>
#include <random>
#include <string>
#include <vector>

namespace esphome::host {
void setup_preferences();
// From the host platform's core.cpp, which also has its main()
char **get_argv() { return nullptr; }
const char *get_reexec_path() { return nullptr; }
}  // namespace esphome::host

// The entity lists ESPHome generates for a device: none are registered here
namespace esphome::app_lists {
extern binary_sensor::BinarySensor *const APP_BINARY_SENSOR_LIST[1] = {};
extern climate::Climate *const APP_CLIMATE_LIST[1] = {};
extern sensor::Sensor *const APP_SENSOR_LIST[1] = {};
extern switch_::Switch *const APP_SWITCH_LIST[1] = {};
extern select::Select *const APP_SELECT_LIST[1] = {};
}  // namespace esphome::app_lists

using namespace esphome;
using climate::ClimateCall;
using Entity = climate_ir::ClimateIR;

// ------------------------------------------------------------- recording

/// A transmitter that records what is sent: marks and spaces, each send
/// repeated send_times times with send_wait microseconds between.
class Recorder : public remote_base::RemoteTransmitterBase {
 public:
  Recorder() : RemoteTransmitterBase(nullptr) {}
  std::vector<long> durations;  // mark, space, mark, ...
  uint32_t frequency = 0;

  void add(bool isMark, long length) {
    if (length <= 0 || (this->durations.empty() && !isMark))
      return;
    if (!this->durations.empty() && (this->durations.size() % 2 == 1) == isMark)
      this->durations.back() += length;
    else
      this->durations.push_back(length);
  }

 protected:
  void send_internal(uint32_t send_times, uint32_t send_wait) override {
    // Codes sent one after another are separated by a pause
    if (!this->durations.empty())
      this->add(false, 100000);
    for (uint32_t i = 0; i < send_times; i++) {
      if (i > 0)
        this->add(false, send_wait);
      for (int32_t t : this->temp_.get_data())
        this->add(t > 0, t > 0 ? t : -(long) t);
    }
    this->frequency = this->temp_.get_carrier_frequency();
  }
};

// --------------------------------------------------------------- remotes

struct Remote {
  const char *name;  ///< as on the command line, e.g. gree_yan
  std::function<std::unique_ptr<Entity>()> create;
  /// Feature values renamed, e.g. {"vertical", "SWING"} -> "TOGGLE"; the
  /// empty value renames the feature itself
  std::map<std::pair<std::string, std::string>, std::string> rename{};
  /// The platform's temperatures are in Fahrenheit; they are named in
  /// Celsius, as irlingo's Home Assistant entities have them
  bool fahrenheit = false;
};

template<typename T> static std::function<std::unique_ptr<Entity>()> make() {
  return [] { return std::make_unique<T>(); };
}
template<typename T, typename M> static std::function<std::unique_ptr<Entity>()> make_model(M model) {
  return [model] {
    auto entity = std::make_unique<T>();
    entity->set_model(model);
    return entity;
  };
}

static std::vector<Remote> remotes() {
  namespace fg = fujitsu_general;
  return {
      {"airton", make<airton::AirtonClimate>()},
      {"ballu", make<ballu::BalluClimate>()},
      {"coolix",
       make<coolix::CoolixClimate>(),
       {{{"vertical", ""}, "swing"}, {{"vertical", "FIXED"}, "KEEP"}, {{"vertical", "SWING"}, "TOGGLE"}}},
      {"daikin", make<daikin::DaikinClimate>()},
      {"daikin_arc", make<daikin_arc::DaikinArcClimate>()},
      {"daikin_brc", make<daikin_brc::DaikinBrcClimate>()},
      {"delonghi", make<delonghi::DelonghiClimate>()},
      {"emmeti", make<emmeti::EmmetiClimate>()},
      {"friedrich", make<friedrich::FriedrichClimate>(), {}, true},
      {"fujitsu_general_arrah2e", make_model<fg::FujitsuGeneralClimate>(fg::MODEL_ARRAH2E)},
      {"fujitsu_general_arrew4e", make_model<fg::FujitsuGeneralClimate>(fg::MODEL_ARREW4E)},
      {"gree", make_model<gree::GreeClimate>(gree::GREE_GENERIC)},
      {"gree_yan", make_model<gree::GreeClimate>(gree::GREE_YAN)},
      {"gree_yaa", make_model<gree::GreeClimate>(gree::GREE_YAA)},
      {"gree_yac", make_model<gree::GreeClimate>(gree::GREE_YAC)},
      {"gree_yac1fb9", make_model<gree::GreeClimate>(gree::GREE_YAC1FB9)},
      {"gree_yb1fa", make_model<gree::GreeClimate>(gree::GREE_YB1FA)},
      {"gree_yx1ff", make_model<gree::GreeClimate>(gree::GREE_YX1FF)},
      {"gree_yag", make_model<gree::GreeClimate>(gree::GREE_YAG)},
      {"gree_yaw1f", make_model<gree::GreeClimate>(gree::GREE_YAW1F)},
      {"gree_yaa1fb8", make_model<gree::GreeClimate>(gree::GREE_YAA1FB8)},
      {"hitachi_ac344", make<hitachi_ac344::HitachiClimate>()},
      {"hitachi_ac424", make<hitachi_ac424::HitachiClimate>()},
      {"islandaire", make<islandaire::IslandaireClimate>(), {}, true},
      {"midea_ir", make<midea_ir::MideaIR>()},
      {"mistral_ir", make<mistral_ir::MistralIR>()},
      {"mitsubishi", make<mitsubishi::MitsubishiClimate>()},
      {"noblex", make<noblex::NoblexClimate>()},
      {"panasonic_ir_dke", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::DKE)},
      {"panasonic_ir_jke", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::JKE)},
      {"panasonic_ir_lke", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::LKE)},
      {"panasonic_ir_nke", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::NKE)},
      {"panasonic_ir_ckp", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::CKP)},
      {"panasonic_ir_rkr", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::RKR)},
      {"panasonic_ir_pke", make_model<panasonic_ir::PanasonicIrClimate>(panasonic_ir::Model::PKE)},
      {"pd_pioneer_ir", make<pd_pioneer_ir::PDPioneerIR>()},
      {"remko_ar715", make<remko_ar715::RemkoAr715Climate>()},
      {"samsung", make<samsung::SamsungClimate>()},
      {"siemens_ira211", make<siemens_ira211::SiemensIRA211Climate>()},
      {"toshiba", make_model<toshiba::ToshibaClimate>(toshiba::MODEL_GENERIC)},
      {"toshiba_rac_pt1411hwru_c", make_model<toshiba::ToshibaClimate>(toshiba::MODEL_RAC_PT1411HWRU_C)},
      {"toshiba_rac_pt1411hwru_f", make_model<toshiba::ToshibaClimate>(toshiba::MODEL_RAC_PT1411HWRU_F)},
      {"toshiba_ras_2819t", make_model<toshiba::ToshibaClimate>(toshiba::MODEL_RAS_2819T)},
      {"toshiba_seiya", make_model<toshiba::ToshibaClimate>(toshiba::MODEL_SEIYA)},
      {"toshiba_ras_b10n3kv2", make_model<toshiba::ToshibaClimate>(toshiba::MODEL_RAS_B10N3KV2)},
      {"toshiba_ras_25j2kvsg_nd", make<toshiba::ToshibaRas25j2kvsgNdClimate>()},
      {"whynter", make<whynter::Whynter>()},
  };
}

// --------------------------------------------------------------- features

/// A feature value: what it sets in the call. Swing, fan and preset are left
/// out of the call when the entity has them already, as Home Assistant only
/// sends what it changes, and some remotes have buttons that toggle them.
struct Value {
  std::string name;
  std::function<void(ClimateCall &, Entity *)> set;
};

struct Feature {
  std::string name;
  std::vector<Value> values;
  size_t base;
};

static std::string upper(const char *text) {
  std::string s;
  for (const char *c = text; *c; c++)
    if (*c == '+')
      s += "_PLUS";
    else
      s += *c == ' ' || *c == '-' ? '_' : (char) toupper((unsigned char) *c);
  return s;
}

static std::string number(float value) {
  char text[16];
  snprintf(text, sizeof(text), "%.1f", value);
  std::string s = text;
  if (s.size() > 2 && s.compare(s.size() - 2, 2, ".0") == 0)
    s.resize(s.size() - 2);
  return s;
}

/// The features of a platform's climate entity, from its traits
static std::vector<Feature> features(const Remote &remote, Entity *entity) {
  climate::ClimateTraits traits = entity->get_traits();
  std::vector<Feature> fs;

  const std::pair<climate::ClimateMode, const char *> modes[] = {
      {climate::CLIMATE_MODE_HEAT_COOL, "AUTO"}, {climate::CLIMATE_MODE_AUTO, "AUTO"},
      {climate::CLIMATE_MODE_HEAT, "HEAT"},      {climate::CLIMATE_MODE_COOL, "COOL"},
      {climate::CLIMATE_MODE_DRY, "DRY"},        {climate::CLIMATE_MODE_FAN_ONLY, "FAN"},
  };
  Feature mode{"mode", {}, 0};
  for (auto [m, name] : modes) {
    if (!traits.supports_mode(m) ||
        (m == climate::CLIMATE_MODE_AUTO && traits.supports_mode(climate::CLIMATE_MODE_HEAT_COOL)))
      continue;
    if (m == climate::CLIMATE_MODE_COOL)
      mode.base = mode.values.size();
    mode.values.push_back({name, [m](ClimateCall &c, Entity *) { c.set_mode(m); }});
  }
  if (traits.supports_mode(climate::CLIMATE_MODE_OFF))
    fs.push_back({"power",
                  {{"ON", [](ClimateCall &, Entity *) {}},
                   {"OFF", [](ClimateCall &c, Entity *) { c.set_mode(climate::CLIMATE_MODE_OFF); }}},
                  0});
  fs.push_back(mode);

  const std::pair<climate::ClimateFanMode, const char *> fans[] = {
      {climate::CLIMATE_FAN_AUTO, "AUTO"},     {climate::CLIMATE_FAN_QUIET, "QUIET"},
      {climate::CLIMATE_FAN_LOW, "LOW"},       {climate::CLIMATE_FAN_MIDDLE, "MIDDLE"},
      {climate::CLIMATE_FAN_MEDIUM, "MEDIUM"}, {climate::CLIMATE_FAN_HIGH, "HIGH"},
      {climate::CLIMATE_FAN_FOCUS, "FOCUS"},   {climate::CLIMATE_FAN_DIFFUSE, "DIFFUSE"},
      {climate::CLIMATE_FAN_ON, "ON"},         {climate::CLIMATE_FAN_OFF, "OFF"},
  };
  Feature fan{"fan", {}, 0};
  for (auto [f, name] : fans)
    if (traits.supports_fan_mode(f))
      fan.values.push_back({name, [f](ClimateCall &c, Entity *e) {
                              if (e->has_custom_fan_mode() || e->fan_mode != f)
                                c.set_fan_mode(f);
                            }});
  for (const char *custom : traits.get_supported_custom_fan_modes())
    fan.values.push_back({upper(custom), [custom](ClimateCall &c, Entity *e) {
                            if (e->get_custom_fan_mode() != custom)
                              c.set_fan_mode(custom);
                          }});
  if (!fan.values.empty())
    fs.push_back(fan);

  Feature temperature{"temperature", {}, 0};
  float step = traits.get_visual_target_temperature_step();
  float low = traits.get_visual_min_temperature(), high = traits.get_visual_max_temperature();
  for (int i = 0; low + i * step <= high + 0.01f; i++) {
    float t = low + i * step;
    float celsius = remote.fahrenheit ? (t - 32) / 1.8f : t;
    float baseCelsius = low + temperature.base * step;
    if (remote.fahrenheit)
      baseCelsius = (baseCelsius - 32) / 1.8f;
    if (std::fabs(celsius - 22) < std::fabs(baseCelsius - 22))
      temperature.base = temperature.values.size();
    temperature.values.push_back({number(celsius), [t](ClimateCall &c, Entity *) { c.set_target_temperature(t); }});
  }
  fs.push_back(temperature);

  // Swing as irlingo's other remotes name it: vertical or horizontal FIXED
  // and SWING when the platform swings one way only, else swing
  const std::pair<climate::ClimateSwingMode, const char *> swings[] = {
      {climate::CLIMATE_SWING_OFF, "OFF"},
      {climate::CLIMATE_SWING_VERTICAL, "VERTICAL"},
      {climate::CLIMATE_SWING_HORIZONTAL, "HORIZONTAL"},
      {climate::CLIMATE_SWING_BOTH, "BOTH"},
  };
  std::vector<std::pair<climate::ClimateSwingMode, std::string>> supported;
  for (auto [m, name] : swings)
    if (traits.supports_swing_mode(m))
      supported.push_back({m, name});
  Feature swing{"swing", {}, 0};
  if (supported.size() == 2 && supported[0].first == climate::CLIMATE_SWING_OFF &&
      supported[1].first != climate::CLIMATE_SWING_BOTH) {
    swing.name = supported[1].first == climate::CLIMATE_SWING_VERTICAL ? "vertical" : "horizontal";
    supported[0].second = "FIXED";
    supported[1].second = "SWING";
  }
  for (auto [m, name] : supported)
    swing.values.push_back({name, [m](ClimateCall &c, Entity *e) {
                              if (e->swing_mode != m)
                                c.set_swing_mode(m);
                            }});
  if (!swing.values.empty())
    fs.push_back(swing);

  const std::pair<climate::ClimatePreset, const char *> presets[] = {
      {climate::CLIMATE_PRESET_NONE, "NONE"},       {climate::CLIMATE_PRESET_HOME, "HOME"},
      {climate::CLIMATE_PRESET_AWAY, "AWAY"},       {climate::CLIMATE_PRESET_BOOST, "BOOST"},
      {climate::CLIMATE_PRESET_COMFORT, "COMFORT"}, {climate::CLIMATE_PRESET_ECO, "ECO"},
      {climate::CLIMATE_PRESET_SLEEP, "SLEEP"},     {climate::CLIMATE_PRESET_ACTIVITY, "ACTIVITY"},
  };
  Feature preset{"preset", {}, 0};
  for (auto [p, name] : presets)
    if (traits.supports_preset(p))
      preset.values.push_back({name, [p](ClimateCall &c, Entity *e) {
                                 if (e->has_custom_preset() || e->preset != p)
                                   c.set_preset(p);
                               }});
  for (const char *custom : traits.get_supported_custom_presets())
    preset.values.push_back({upper(custom), [custom](ClimateCall &c, Entity *e) {
                               if (e->get_custom_preset() != custom)
                                 c.set_preset(custom);
                             }});
  if (!preset.values.empty())
    fs.push_back(preset);
  return fs;
}

// ------------------------------------------------------------- capturing

struct Code {
  std::vector<long> durations;
  uint32_t frequency;
  bool operator==(const Code &other) const = default;
};

/// What the platform sends when Home Assistant sets a fresh entity to the
/// chosen values
static Code record(const Remote &remote, const std::vector<Feature> &fs, const std::vector<size_t> &chosen) {
  static Recorder recorder;
  // Each capture starts from the state a new device has: nothing restored
  global_preferences->reset();
  recorder.durations.clear();
  recorder.frequency = 0;
  // Never deleted: some platforms leave timers behind in the scheduler
  Entity *entity = remote.create().release();
  entity->set_transmitter(&recorder);
  entity->setup();
  recorder.durations.clear();

  ClimateCall call = entity->make_call();
  // power last, so that OFF replaces the mode
  for (size_t i = fs.size(); i-- > 0;)
    fs[i].values[chosen[i]].set(call, entity);
  call.perform();

  if (!recorder.durations.empty() && recorder.durations.size() % 2 == 0)
    recorder.durations.pop_back();  // the final space is not recorded
  // A code sent without a carrier (mistral_ir's) gets the usual 38 kHz
  return {recorder.durations, recorder.frequency ? recorder.frequency : 38000};
}

static std::string renamed(const Remote &remote, const std::string &feature, const std::string &value) {
  auto found = remote.rename.find({feature, value});
  return found == remote.rename.end() ? value : found->second;
}

static void capture(const Remote &remote, const std::vector<Feature> &fs, const std::vector<size_t> &chosen) {
  Code code = record(remote, fs, chosen);
  printf("{\"features\": {");
  for (size_t i = 0; i < fs.size(); i++)
    printf("%s\"%s\": \"%s\"", i ? ", " : "",
           renamed(remote, fs[i].name, "").c_str()[0] ? renamed(remote, fs[i].name, "").c_str() : fs[i].name.c_str(),
           renamed(remote, fs[i].name, fs[i].values[chosen[i]].name).c_str());
  printf("}, \"frequency\": %u, \"durations\": [", (unsigned) code.frequency);
  for (size_t i = 0; i < code.durations.size(); i++)
    printf("%s%ld", i ? ", " : "", code.durations[i]);
  printf("]}\n");
}

/// The features without the values that change nothing: a value is kept when
/// its code differs from the base code, or, for the base value, when another
/// value's code does. A feature left with one value is dropped.
static std::vector<Feature> effective(const Remote &remote, const std::vector<Feature> &fs) {
  std::vector<size_t> base;
  for (const Feature &f : fs)
    base.push_back(f.base);
  Code baseCode = record(remote, fs, base);
  std::vector<Feature> kept;
  for (size_t i = 0; i < fs.size(); i++) {
    Feature f{fs[i].name, {}, 0};
    for (size_t v = 0; v < fs[i].values.size(); v++) {
      std::vector<size_t> chosen = base;
      chosen[i] = v;
      if (v == fs[i].base) {
        f.base = f.values.size();
        f.values.push_back(fs[i].values[v]);
      } else if (!(record(remote, fs, chosen) == baseCode)) {
        f.values.push_back(fs[i].values[v]);
      }
    }
    if (f.values.size() > 1)
      kept.push_back(f);
  }
  return kept;
}

int main(int argc, char *argv[]) {
  if (argc < 2) {
    fprintf(stderr, "usage: %s list | REMOTE [RANDOM [SEED]] | REMOTE all\n", argv[0]);
    return 2;
  }
  // As the setup() ESPHome generates for a device
  new (&App) Application();
  // Preferences kept in memory only: without these the host platform would
  // save them in ~/.esphome/prefs
  unsetenv("ESPHOME_PREFDIR");
  unsetenv("HOME");
  host::setup_preferences();
  std::vector<Remote> all_remotes = remotes();
  if (strcmp(argv[1], "list") == 0) {
    for (const Remote &r : all_remotes)
      printf("%s\n", r.name);
    return 0;
  }
  const Remote *remote = nullptr;
  for (const Remote &r : all_remotes)
    if (strcmp(r.name, argv[1]) == 0)
      remote = &r;
  if (remote == nullptr) {
    fprintf(stderr, "Unknown remote %s, see: %s list\n", argv[1], argv[0]);
    return 2;
  }
  bool all = argc > 2 && strcmp(argv[2], "all") == 0;
  int randomCount = argc > 2 && !all ? atoi(argv[2]) : 300;
  unsigned seed = argc > 3 ? atoi(argv[3]) : 1;

  global_preferences->reset();
  Entity *probe = remote->create().release();
  probe->setup();
  std::vector<Feature> fs = effective(*remote, features(*remote, probe));

  std::vector<size_t> base;
  for (const Feature &f : fs)
    base.push_back(f.base);
  capture(*remote, fs, base);
  for (size_t i = 0; i < fs.size(); i++)
    for (size_t v = 0; v < fs[i].values.size(); v++)
      if (v != fs[i].base) {
        std::vector<size_t> chosen = base;
        chosen[i] = v;
        capture(*remote, fs, chosen);
      }
  if (all) {
    std::vector<size_t> chosen(fs.size(), 0);
    while (true) {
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
    capture(*remote, fs, chosen);
  }
  return 0;
}
