#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <optional>
#include <string>

namespace {

std::optional<double> parse_number(const std::string& text) {
    char* end = nullptr;
    errno = 0;
    const double value = std::strtod(text.c_str(), &end);
    if (end == text.c_str() || *end != '\0' || errno == ERANGE || !std::isfinite(value)) {
        return std::nullopt;
    }
    return value;
}

double heat_index_c(double air_temp_c, double humidity) {
    const double temperature_f = air_temp_c * 9.0 / 5.0 + 32.0;
    double preliminary = 0.5 * (
        temperature_f + 61.0 + (temperature_f - 68.0) * 1.2 + humidity * 0.094
    );
    preliminary = 0.5 * (preliminary + temperature_f);
    if (preliminary < 80.0) {
        return (preliminary - 32.0) * 5.0 / 9.0;
    }

    double result_f = -42.379 + 2.04901523 * temperature_f
        + 10.14333127 * humidity - 0.22475541 * temperature_f * humidity
        - 0.00683783 * temperature_f * temperature_f - 0.05481717 * humidity * humidity
        + 0.00122874 * temperature_f * temperature_f * humidity
        + 0.00085282 * temperature_f * humidity * humidity
        - 0.00000199 * temperature_f * temperature_f * humidity * humidity;

    if (humidity < 13.0 && temperature_f >= 80.0 && temperature_f <= 112.0) {
        const double adjustment = ((13.0 - humidity) / 4.0)
            * std::sqrt(std::max(0.0, (17.0 - std::abs(temperature_f - 95.0)) / 17.0));
        result_f -= adjustment;
    } else if (humidity > 85.0 && temperature_f >= 80.0 && temperature_f <= 87.0) {
        result_f += ((humidity - 85.0) / 10.0) * ((87.0 - temperature_f) / 5.0);
    }
    return (result_f - 32.0) * 5.0 / 9.0;
}

std::string risk_level(double value) {
    if (value < 26.7) return "normal";
    if (value < 32.2) return "caution";
    if (value < 39.4) return "extreme_caution";
    if (value < 51.7) return "danger";
    return "extreme_danger";
}

void print_usage(const char* program) {
    std::cout << "UTENS heat-index calculator\n"
              << "Usage: " << program << " --air-temp-c VALUE --humidity-pct VALUE\n"
              << "Valid ranges: air temperature -80..80 C; relative humidity 0..100%.\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    if (argc == 2 && std::string(argv[1]) == "--help") {
        print_usage(argv[0]);
        return 0;
    }
    if (argc != 5) {
        print_usage(argv[0]);
        std::cerr << "Error: both --air-temp-c and --humidity-pct are required.\n";
        return 2;
    }

    std::optional<double> air_temp;
    std::optional<double> humidity;
    for (int index = 1; index < argc; index += 2) {
        const std::string option(argv[index]);
        const auto parsed = parse_number(argv[index + 1]);
        if (!parsed.has_value()) {
            std::cerr << "Error: " << option << " must be a finite number.\n";
            return 2;
        }
        if (option == "--air-temp-c") {
            if (air_temp.has_value()) {
                std::cerr << "Error: duplicate --air-temp-c option.\n";
                return 2;
            }
            air_temp = parsed;
        } else if (option == "--humidity-pct") {
            if (humidity.has_value()) {
                std::cerr << "Error: duplicate --humidity-pct option.\n";
                return 2;
            }
            humidity = parsed;
        } else {
            std::cerr << "Error: unknown option '" << option << "'.\n";
            return 2;
        }
    }
    if (!air_temp || !humidity) {
        std::cerr << "Error: both --air-temp-c and --humidity-pct are required.\n";
        return 2;
    }
    if (*air_temp < -80.0 || *air_temp > 80.0 || *humidity < 0.0 || *humidity > 100.0) {
        std::cerr << "Error: input values are outside the supported range.\n";
        return 2;
    }

    const double index = heat_index_c(*air_temp, *humidity);
    if (!std::isfinite(index)) {
        std::cerr << "Error: calculation failed.\n";
        return 2;
    }
    std::cout << std::fixed << std::setprecision(3)
              << "{\"air_temperature_c\":" << *air_temp
              << ",\"relative_humidity_pct\":" << *humidity
              << ",\"heat_index_c\":" << index
              << ",\"heat_risk\":\"" << risk_level(index) << "\"}\n";
    return 0;
}
