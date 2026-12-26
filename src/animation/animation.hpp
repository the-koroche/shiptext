#pragma once
#include "config/config.hpp"
#include <algorithm>
#include <cmath>
#include <map>
#include <random>
#include <string>
#include <utility>
#include <vector>

// Shared random helpers
inline std::mt19937& rng() {
    static std::mt19937 gen(std::random_device{}());
    return gen;
}

inline double randDouble(double lo, double hi) {
    if (lo > hi) std::swap(lo, hi);
    return std::uniform_real_distribution<double>(lo, hi)(rng());
}

inline int randInt(int lo, int hi) {
    if (lo > hi) std::swap(lo, hi);
    return std::uniform_int_distribution<int>(lo, hi)(rng());
}

struct Color {
    int r = 255, g = 255, b = 255;

    static Color fromName(const std::string& name) {
        static const std::map<std::string, Color> table = {
            {"red",     {255,  60,  60}},
            {"orange",  {255, 140,  40}},
            {"yellow",  {255, 220,  40}},
            {"green",   { 60, 220,  80}},
            {"cyan",    { 40, 220, 220}},
            {"blue",    { 60, 120, 255}},
            {"purple",  {180,  80, 255}},
            {"magenta", {255,  60, 200}},
            {"pink",    {255, 120, 180}},
            {"white",   {255, 255, 255}},
            {"gray",    {180, 180, 180}},
            {"grey",    {180, 180, 180}},
            {"lime",    {120, 255,  40}},
            {"teal",    { 40, 180, 180}},
            {"gold",    {255, 200,  40}},
        };
        auto it = table.find(toLower(name));
        return it != table.end() ? it->second : Color{255, 255, 255};
    }

    static Color randomFull() {
        return {randInt(0, 255), randInt(0, 255), randInt(0, 255)};
    }

    static Color randomBright() {
        static const char* names[] = {
            "red", "orange", "yellow", "green", "cyan",
            "blue", "purple", "magenta", "pink", "lime", "gold"
        };
        return fromName(names[randInt(0, static_cast<int>(std::size(names)) - 1)]);
    }

    // Scale RGB components by a factor in [0.0, 1.0]
    Color scaled(double factor) const {
        factor = std::clamp(factor, 0.0, 1.0);
        return {
            static_cast<int>(r * factor),
            static_cast<int>(g * factor),
            static_cast<int>(b * factor)
        };
    }
};


// ---------------------------------------------------------------------------

static double easeLinear(double t) { return t; }

static double easeQuadIn(double t)    { return t * t; }
static double easeQuadOut(double t)   { return 1.0 - (1.0 - t) * (1.0 - t); }
static double easeQuadInOut(double t) {
    return t < 0.5 ? 2.0 * t * t : 1.0 - std::pow(-2.0 * t + 2.0, 2.0) / 2.0;
}

static double easeCubicIn(double t)    { return t * t * t; }
static double easeCubicOut(double t)   { return 1.0 - std::pow(1.0 - t, 3.0); }
static double easeCubicInOut(double t) {
    return t < 0.5 ? 4.0 * t * t * t
                   : 1.0 - std::pow(-2.0 * t + 2.0, 3.0) / 2.0;
}

static double easeExpIn(double t) {
    return t == 0.0 ? 0.0 : std::pow(2.0, 10.0 * t - 10.0);
}
static double easeExpOut(double t) {
    return t == 1.0 ? 1.0 : 1.0 - std::pow(2.0, -10.0 * t);
}
static double easeExpInOut(double t) {
    if (t == 0.0) return 0.0;
    if (t == 1.0) return 1.0;
    if (t < 0.5) return std::pow(2.0, 20.0 * t - 10.0) / 2.0;
    return (2.0 - std::pow(2.0, -20.0 * t + 10.0)) / 2.0;
}

static double easeSineIn(double t)    { return 1.0 - std::cos((t * 3.141592653589793) / 2.0); }
static double easeSineOut(double t)   { return std::sin((t * 3.141592653589793) / 2.0); }
static double easeSineInOut(double t) { return -(std::cos(3.141592653589793 * t) - 1.0) / 2.0; }

using EaseFn = double (*)(double);

static EaseFn selectEasing(EasingKind kind, EasingType type) {
    switch (kind) {
    case EasingKind::Linear: return easeLinear;
    case EasingKind::Quad:
        if (type == EasingType::In)  return easeQuadIn;
        if (type == EasingType::Out) return easeQuadOut;
        return easeQuadInOut;
    case EasingKind::Cubic:
        if (type == EasingType::In)  return easeCubicIn;
        if (type == EasingType::Out) return easeCubicOut;
        return easeCubicInOut;
    case EasingKind::Exponential:
        if (type == EasingType::In)  return easeExpIn;
        if (type == EasingType::Out) return easeExpOut;
        return easeExpInOut;
    case EasingKind::Sine:
        if (type == EasingType::In)  return easeSineIn;
        if (type == EasingType::Out) return easeSineOut;
        return easeSineInOut;
    }
    return easeCubicInOut;
}

// ---------------------------------------------------------------------------
// Ship Entity
// ---------------------------------------------------------------------------


struct Ship {
    std::string shape;
    double      age        = 0.0;
    double      lifetime   = 1.0;
    int         y          = 0;
    bool        bold       = false;
    bool        goRight    = true;
    Color       color;
    double      brightness = 1.0; // Individual ship brightness multiplier
};

// ---------------------------------------------------------------------------
// Terminal RAII Controller (Linux)
// ---------------------------------------------------------------------------


inline const std::vector<std::string> kShipsRight = {
    "=>", "->", ">=", ">-", "-=>", ">>", ")=>", ")==}",
    ">=]", "|=>", "H=}", "<=>", "]==>", "[=>", "}=>>",
    "O=>", "D=>", "P=>", "X=>", "Q=>", "/=>", "\\=>",
    "|->", "==>>", "<==>", "}=}", "]-=>", "(:=>", "I==>"
};

inline const std::vector<std::string> kShipsLeft = {
    "<=", "<-", "=<", "-<", "<=-", "<<", "<=(", "{==(",
    "[<=", "<=|", "{=H", "<=>", "<==[", "]<=", "<<={",
    "<=O", "<=D", "<=P", "<=X", "<=Q", "<=\\", "<=/",
    "<-|", "<<==", "<==>", "{={", "<=-[", "<=:)", "<==I"
};

// ---------------------------------------------------------------------------
// Screen Buffer Cell
// ---------------------------------------------------------------------------

