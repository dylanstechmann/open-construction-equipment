// SPDX-License-Identifier: Apache-2.0
// Deterministic stdin/stdout vector driver for Python <-> C++17 InterlockGateV2 parity testing.
// SIMULATION-ONLY, non-safety-rated host reference.
#include "interlock_gate_v2.hpp"

#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

using oce::mpg01::Config;
using oce::mpg01::DriveArchitecture;
using oce::mpg01::FaultFlags;
using oce::mpg01::MoveKind;
using oce::mpg01::State;
using oce::mpg01::VehicleEnvelope;
using oce::mpg01::v2::ConfigV2;
using oce::mpg01::v2::DecisionV2;
using oce::mpg01::v2::InterlockGateV2;
using oce::mpg01::v2::MoveEvaluationInputV2;
using oce::mpg01::v2::OilGrade;
using oce::mpg01::v2::to_string;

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

FaultFlags parse_flags6(const std::string& token) {
  if (token.size() != 6) {
    throw std::invalid_argument("flags6 token must have length 6: " + token);
  }
  for (const char ch : token) {
    if (ch != '0' && ch != '1') {
      throw std::invalid_argument("flags6 token must contain only 0/1: " + token);
    }
  }
  FaultFlags f;
  f.estop_active = (token[0] == '1');
  f.light_curtain_breached = (token[1] == '1');
  f.latch_fault = (token[2] == '1');
  f.hydraulic_pressure_drop = (token[3] == '1');
  f.limit_switch_fault = (token[4] == '1');
  f.slack_chain_fault = (token[5] == '1');
  return f;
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
      throw std::invalid_argument("empty item in integer CSV token: " + token);
    }
    out.push_back(parse_int_strict(item));
  }
  if (token.back() == ',') {
    throw std::invalid_argument("trailing comma in integer CSV token: " + token);
  }
  return out;
}

std::vector<std::pair<int, int>> parse_csv_cells(const std::string& token) {
  std::vector<std::pair<int, int>> out;
  if (token == "-") {
    return out;
  }
  if (token.empty()) {
    throw std::invalid_argument("empty cell CSV token");
  }
  if (token.back() == ',') {
    throw std::invalid_argument("trailing comma in cell CSV token: " + token);
  }
  std::stringstream ss(token);
  std::string item;
  while (std::getline(ss, item, ',')) {
    const std::size_t colon = item.find(':');
    if (colon == std::string::npos || colon == 0 || colon + 1 >= item.size()) {
      throw std::invalid_argument("cell token must be level:bay: " + item);
    }
    const int lvl = parse_int_strict(item.substr(0, colon));
    const int bay = parse_int_strict(item.substr(colon + 1));
    out.emplace_back(lvl, bay);
  }
  return out;
}

std::vector<bool> parse_occ_bits(const std::string& token) {
  std::vector<bool> out;
  out.reserve(token.size());
  for (const char ch : token) {
    if (ch == '0') {
      out.push_back(false);
    } else if (ch == '1') {
      out.push_back(true);
    } else {
      throw std::invalid_argument("occ_bits must contain only 0/1: " + token);
    }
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

void print_decision(const DecisionV2& dec) {
  std::cout << oce::mpg01::to_string(dec.state) << ' ' << (dec.permitted ? 1 : 0) << ' ';
  for (std::size_t i = 0; i < dec.reasons.size(); ++i) {
    if (i > 0) std::cout << ',';
    std::cout << to_string(dec.reasons[i]);
  }
  std::cout << ' ' << std::fixed << std::setprecision(6) << dec.required_arrest_drop_m
            << ' ' << (dec.cooler_fan_command ? 1 : 0)
            << ' ' << (dec.fan_stall_derate ? 1 : 0) << '\n';
}

}  // namespace

int main() {
  try {
    std::unique_ptr<InterlockGateV2> gate;
    std::string line;
    while (std::getline(std::cin, line)) {
      if (line.empty()) continue;
      std::istringstream iss(line);
      std::vector<std::string> tok;
      std::string word;
      while (iss >> word) {
        tok.push_back(word);
      }
      if (tok.empty()) continue;
      const std::string& cmd = tok[0];

      if (cmd == "CONFIG") {
        if (tok.size() != 6) {
          throw std::invalid_argument("CONFIG requires 5 arguments");
        }
        Config cfg;
        cfg.levels = parse_int_strict(tok[1]);
        cfg.bays = parse_int_strict(tok[2]);
        cfg.horizontal_slide_levels = parse_csv_ints(tok[3]);
        if (tok[4] == "hyd_2to1") {
          cfg.drive_architecture = DriveArchitecture::hyd_2to1;
        } else if (tok[4] == "chain_hoist") {
          cfg.drive_architecture = DriveArchitecture::chain_hoist;
        } else {
          throw std::invalid_argument("unknown drive architecture: " + tok[4]);
        }
        ConfigV2 v2;
        if (tok[5] == "ISO_VG46") {
          v2.oil_grade = OilGrade::iso_vg46;
        } else if (tok[5] == "HVLP_VG32") {
          v2.oil_grade = OilGrade::hvlp_vg32;
        } else {
          throw std::invalid_argument("unknown oil grade: " + tok[5]);
        }
        gate = std::make_unique<InterlockGateV2>(cfg, v2);
        std::cout << "CONFIG_OK\n";
      } else if (cmd == "ARM") {
        if (!gate) throw std::invalid_argument("ARM before CONFIG");
        if (tok.size() != 2) throw std::invalid_argument("ARM requires 1 argument");
        print_decision(gate->arm(parse_flag_strict(tok[1])));
      } else if (cmd == "RESET") {
        if (!gate) throw std::invalid_argument("RESET before CONFIG");
        if (tok.size() != 6) throw std::invalid_argument("RESET requires 5 arguments");
        const FaultFlags fa = parse_flags6(tok[1]);
        const bool has_b = (tok[2] != "-");
        const FaultFlags fb = has_b ? parse_flags6(tok[2]) : FaultFlags{};
        const double skew = parse_double(tok[3]);
        const bool bumper = parse_flag_strict(tok[4]);
        const bool motion = parse_flag_strict(tok[5]);
        print_decision(gate->reset(fa, motion, has_b, fb, skew, bumper));
      } else if (cmd == "ENV") {
        if (!gate) throw std::invalid_argument("ENV before CONFIG");
        if (tok.size() != 5) throw std::invalid_argument("ENV requires 4 arguments");
        VehicleEnvelope veh;
        veh.mass_kg = parse_double(tok[1]);
        veh.length_m = parse_double(tok[2]);
        veh.width_m = parse_double(tok[3]);
        veh.height_m = parse_double(tok[4]);
        print_decision(gate->check_vehicle_envelope(veh));
      } else if (cmd == "MOVE") {
        if (!gate) throw std::invalid_argument("MOVE before CONFIG");
        if (tok.size() != 22) throw std::invalid_argument("MOVE requires 21 arguments");
        MoveEvaluationInputV2 in;
        in.move.kind = parse_move_kind(tok[1]);
        in.move.from_level = parse_int_strict(tok[2]);
        in.move.from_bay = parse_int_strict(tok[3]);
        in.move.to_level = parse_int_strict(tok[4]);
        in.move.to_bay = parse_int_strict(tok[5]);
        in.occupied = parse_occ_bits(tok[6]);
        in.oil_temp_c = parse_double(tok[7]);
        in.active_lift_bays = parse_int_strict(tok[8]);
        in.active_hpu_power_w = parse_double(tok[9]);
        in.requested_move_hpu_power_w = parse_double(tok[10]);
        in.faults = parse_flags6(tok[11]);
        in.channel_b_present = (tok[12] != "-");
        in.channel_b = in.channel_b_present ? parse_flags6(tok[12]) : FaultFlags{};
        in.active_vertical_bays = parse_csv_ints(tok[13]);
        in.scan_dt_ms = parse_double(tok[14]);
        in.cylinder_skew_mm = parse_double(tok[15]);
        in.rear_bumper_contact = parse_flag_strict(tok[16]);
        in.quarantined_bays = parse_csv_ints(tok[17]);
        in.ev_dock_energized_cells = parse_csv_cells(tok[18]);
        in.on_backup_power = parse_flag_strict(tok[19]);
        in.backup_inverter_rating_w = parse_double(tok[20]);
        in.cooler_fan_tach_ok = parse_flag_strict(tok[21]);
        print_decision(gate->evaluate_move(in));
      } else {
        throw std::invalid_argument("unknown command: " + cmd);
      }
    }
    return 0;
  } catch (const std::exception& exc) {
    std::cerr << "PARITY_DRIVER_V2_ERROR: " << exc.what() << '\n';
    return 2;
  }
}
