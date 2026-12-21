// SPDX-License-Identifier: Apache-2.0
// Deterministic stdin/stdout vector driver for Python <-> C++17 InterlockGate parity testing.
// SIMULATION-ONLY, non-safety-rated host reference.
#include "interlock_gate.hpp"

#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using namespace oce::mpg01;

double parse_double(const std::string& token) {
  if (token == "nan" || token == "NaN") {
    return std::numeric_limits<double>::quiet_NaN();
  }
  if (token == "inf" || token == "+inf") {
    return std::numeric_limits<double>::infinity();
  }
  if (token == "-inf") {
    return -std::numeric_limits<double>::infinity();
  }
  std::size_t pos = 0;
  const double value = std::stod(token, &pos);
  if (pos != token.size()) {
    throw std::invalid_argument("trailing characters in double token: " + token);
  }
  return value;
}

int parse_int_strict(const std::string& token) {
  std::size_t pos = 0;
  const int value = std::stoi(token, &pos);
  if (pos != token.size()) {
    throw std::invalid_argument("trailing characters in int token: " + token);
  }
  return value;
}

bool parse_flag_strict(const std::string& token) {
  if (token == "0") return false;
  if (token == "1") return true;
  throw std::invalid_argument("flag token must be 0 or 1: " + token);
}

std::vector<int> parse_csv_ints(const std::string& token) {
  std::vector<int> out;
  if (token == "-") {
    return out;
  }
  if (token.empty()) {
    throw std::invalid_argument("empty integer CSV token");
  }
  std::stringstream ss(token);
  std::string item;
  while (std::getline(ss, item, ',')) {
    if (item.empty()) {
      throw std::invalid_argument("empty element in integer CSV: " + token);
    }
    out.push_back(parse_int_strict(item));
  }
  if (token.back() == ',') {
    throw std::invalid_argument("trailing comma in integer CSV: " + token);
  }
  return out;
}

MoveKind parse_move_kind(const std::string& token) {
  if (token == "SHUTTLE_LEFT") return MoveKind::shuttle_left;
  if (token == "SHUTTLE_RIGHT") return MoveKind::shuttle_right;
  if (token == "LIFT_UP") return MoveKind::lift_up;
  if (token == "LIFT_DOWN") return MoveKind::lift_down;
  throw std::invalid_argument("unknown MoveKind: " + token);
}

void require_no_trailing(std::istringstream& iss, const std::string& cmd) {
  std::string extra;
  if (iss >> extra) {
    throw std::invalid_argument("unexpected trailing token on " + cmd + ": " + extra);
  }
}

void print_decision(const Decision& d) {
  std::cout << to_string(d.state) << "|" << (d.permitted ? "1" : "0") << "|";
  for (std::size_t i = 0; i < d.reasons.size(); ++i) {
    if (i > 0) std::cout << ",";
    std::cout << to_string(d.reasons[i]);
  }
  std::cout << "|" << std::fixed << std::setprecision(6) << d.required_arrest_drop_m << "\n";
}

}  // namespace

int main() {
  try {
    std::unique_ptr<InterlockGate> gate;
    std::string line;
    while (std::getline(std::cin, line)) {
      if (line.empty()) continue;
      std::istringstream iss(line);
      std::string cmd;
      if (!(iss >> cmd)) continue;
      if (cmd == "CONFIG") {
        std::string lv_s, bay_s, slide_csv, arch;
        std::string mass_s, len_s, wid_s, hgt_s, drop_s, inh_s, res_s, conc_s, hpu_s;
        if (!(iss >> lv_s >> bay_s >> slide_csv >> arch >>
              mass_s >> len_s >> wid_s >> hgt_s >> drop_s >>
              inh_s >> res_s >> conc_s >> hpu_s)) {
          throw std::invalid_argument("truncated CONFIG command");
        }
        require_no_trailing(iss, cmd);
        Config cfg{};
        cfg.levels = parse_int_strict(lv_s);
        cfg.bays = parse_int_strict(bay_s);
        cfg.horizontal_slide_levels = parse_csv_ints(slide_csv);
        if (arch == "hyd_2to1") {
          cfg.drive_architecture = DriveArchitecture::hyd_2to1;
        } else if (arch == "chain_hoist") {
          cfg.drive_architecture = DriveArchitecture::chain_hoist;
        } else {
          throw std::invalid_argument("unknown drive architecture: " + arch);
        }
        cfg.max_vehicle_mass_kg = parse_double(mass_s);
        cfg.max_vehicle_length_m = parse_double(len_s);
        cfg.max_vehicle_width_m = parse_double(wid_s);
        cfg.max_vehicle_height_m = parse_double(hgt_s);
        cfg.latch_free_drop_height_m = parse_double(drop_s);
        cfg.oil_temp_inhibit_c = parse_double(inh_s);
        cfg.oil_temp_resume_c = parse_double(res_s);
        cfg.max_concurrent_lift_bays = parse_int_strict(conc_s);
        cfg.hpu_nominal_rating_w = parse_double(hpu_s);
        gate = std::make_unique<InterlockGate>(cfg);
      } else if (cmd == "ARM") {
        if (!gate) throw std::invalid_argument("ARM before CONFIG");
        std::string motion_s;
        if (!(iss >> motion_s)) throw std::invalid_argument("truncated ARM command");
        require_no_trailing(iss, cmd);
        print_decision(gate->arm(parse_flag_strict(motion_s)));
      } else if (cmd == "RESET") {
        if (!gate) throw std::invalid_argument("RESET before CONFIG");
        std::string estop_s, curtain_s, latch_s, hyd_s, lim_s, slack_s, motion_s;
        if (!(iss >> estop_s >> curtain_s >> latch_s >> hyd_s >> lim_s >> slack_s >> motion_s)) {
          throw std::invalid_argument("truncated RESET command");
        }
        require_no_trailing(iss, cmd);
        FaultFlags flags{
            parse_flag_strict(estop_s),
            parse_flag_strict(curtain_s),
            parse_flag_strict(latch_s),
            parse_flag_strict(hyd_s),
            parse_flag_strict(lim_s),
            parse_flag_strict(slack_s),
        };
        print_decision(gate->reset(flags, parse_flag_strict(motion_s)));
      } else if (cmd == "ENVELOPE") {
        if (!gate) throw std::invalid_argument("ENVELOPE before CONFIG");
        std::string m_s, l_s, w_s, h_s;
        if (!(iss >> m_s >> l_s >> w_s >> h_s)) {
          throw std::invalid_argument("truncated ENVELOPE command");
        }
        require_no_trailing(iss, cmd);
        VehicleEnvelope veh{parse_double(m_s), parse_double(l_s), parse_double(w_s), parse_double(h_s)};
        print_decision(gate->check_vehicle_envelope(veh));
      } else if (cmd == "MOVE") {
        if (!gate) throw std::invalid_argument("MOVE before CONFIG");
        std::string bits, mk_s, sr_s, sc_s, dr_s, dc_s, oil_s, act_bays_s, act_w_s, req_w_s;
        std::string estop_s, curtain_s, latch_s, hyd_s, lim_s, slack_s, vbays_s;
        if (!(iss >> bits >> mk_s >> sr_s >> sc_s >> dr_s >> dc_s >> oil_s >> act_bays_s >>
              act_w_s >> req_w_s >> estop_s >> curtain_s >> latch_s >> hyd_s >> lim_s >> slack_s >> vbays_s)) {
          throw std::invalid_argument("truncated MOVE command");
        }
        require_no_trailing(iss, cmd);
        MoveEvaluationInput inp{};
        inp.occupied.reserve(bits.size());
        for (const char ch : bits) {
          if (ch == '0') {
            inp.occupied.push_back(false);
          } else if (ch == '1') {
            inp.occupied.push_back(true);
          } else {
            throw std::invalid_argument(std::string("invalid occupancy bit: ") + ch);
          }
        }
        inp.move = {
            parse_move_kind(mk_s),
            parse_int_strict(sr_s),
            parse_int_strict(sc_s),
            parse_int_strict(dr_s),
            parse_int_strict(dc_s),
        };
        inp.oil_temp_c = parse_double(oil_s);
        inp.active_lift_bays = parse_int_strict(act_bays_s);
        inp.active_hpu_power_w = parse_double(act_w_s);
        inp.requested_move_hpu_power_w = parse_double(req_w_s);
        inp.faults = {
            parse_flag_strict(estop_s),
            parse_flag_strict(curtain_s),
            parse_flag_strict(latch_s),
            parse_flag_strict(hyd_s),
            parse_flag_strict(lim_s),
            parse_flag_strict(slack_s),
        };
        inp.active_vertical_bays = parse_csv_ints(vbays_s);
        print_decision(gate->evaluate_move(inp));
      } else {
        throw std::invalid_argument("unknown parity command: " + cmd);
      }
    }
    return 0;
  } catch (const std::exception& exc) {
    std::cerr << "ERROR: " << exc.what() << "\n";
    return 2;
  }
}
