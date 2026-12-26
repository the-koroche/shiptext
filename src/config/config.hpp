#pragma once
#include <algorithm>
#include <cctype>
#include <fstream>
#include <iostream>
#include <random>
#include <string>
// Thread-local/static Mersenne Twister PRNG
static std::mt19937& rng() {
    static std::mt19937 gen(std::random_device{}());
    return gen;
}

static double randDouble(double lo, double hi) {
    if (lo > hi) std::swap(lo, hi);
    return std::uniform_real_distribution<double>(lo, hi)(rng());
}

static int randInt(int lo, int hi) {
    if (lo > hi) std::swap(lo, hi);
    return std::uniform_int_distribution<int>(lo, hi)(rng());
}

inline std::string toLower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

// Strict string-to-double parser (rejects trailing garbage)
inline bool parseDouble(const std::string& s, double& out) {
    try {
        size_t idx = 0;
        out = std::stod(s, &idx);
        return idx == s.size();
    } catch (...) {
        return false;
    }
}

// Strict string-to-int parser
inline bool parseInt(const std::string& s, int& out) {
    try {
        size_t idx = 0;
        out = std::stoi(s, &idx);
        return idx == s.size();
    } catch (...) {
        return false;
    }
}

// ---------------------------------------------------------------------------
// Color
// ---------------------------------------------------------------------------


struct Config {
    double      fps            = 60.0;
    double      spawnRate      = 10.0;   // Ships per second (0 = pause spawning)
    double      lifetime       = 2.0;
    double      lifetimeRandom = 0.5;
    Direction   direction      = Direction::Right;
    EasingKind  easing         = EasingKind::Cubic;
    EasingType  easingType     = EasingType::InOut;
    double      fadeIn         = 0.15;
    double      fadeOut        = 0.15;
    std::string colorMode      = "white";
    std::string brightnessType = "distance"; // 'random' or 'distance'
    double      brightnessMin  = 0.2;
    double      brightnessMax  = 1.0;
    double      boldChance     = 0.25;

    // Drawing bounds (0 width/height = auto-fit full terminal)
    int originX = 0;
    int originY = 0;
    int regionW = 0;
    int regionH = 0;

    std::string socketPath;
    bool        noAltScreen  = false;    // Keep main terminal scrollback
    bool        screensaver  = false;    // Exit on any key press
    bool        block        = false;    // Ignore local exit inputs & signals
    bool        showInfo     = false;    // Show FPS & Total ships overlay

    static void printHelp() {
        std::cout <<
            "\033[1;36mshiptext\033[0m - animated ASCII ships in the terminal (Linux)\n\n"
            "\033[1;33mUsage:\033[0m shiptext [options]\n\n"
            "\033[1;32mOptions:\033[0m\n"
            "  \033[33m-c,  --config\033[0m <path>           Load options from a text file (key=value)\n"
            "  \033[33m-f,  --fps\033[0m <int>               Frames per second (1..1000)             \033[90m[60]\033[0m\n"
            "  \033[33m-r,  --spawnrate\033[0m <int>         Ships per second (0 = none)             \033[90m[10]\033[0m\n"
            "  \033[33m-l,  --lifetime\033[0m <float>        Base lifetime in seconds (> 0)          \033[90m[2.0]\033[0m\n"
            "  \033[33m-lr, --lifetime-random\033[0m <float> Random variation of lifetime            \033[90m[0.5]\033[0m\n"
            "  \033[33m-d,  --direction\033[0m <left|right|both>                                     \033[90m[right]\033[0m\n"
            "  \033[33m-e,  --easing\033[0m <linear|cubic|quad|exponential|sine>                     \033[90m[cubic]\033[0m\n"
            "  \033[33m-et, --easing-type\033[0m <in|out|inout>                                      \033[90m[inout]\033[0m\n"
            "  \033[33m-fi, --fade-in\033[0m <float>         Fade-in as fraction of region width     \033[90m[0.15]\033[0m\n"
            "  \033[33m-fo, --fade-out\033[0m <float>        Fade-out as fraction of region width    \033[90m[0.15]\033[0m\n"
            "  \033[33m-C,  --color\033[0m <name|random|randombright>                                \033[90m[white]\033[0m\n"
            "  \033[33m-bt, --brightness-type\033[0m <distance|random>                       \033[90m[distance]\033[0m\n"
            "  \033[33m-bm, --brightness-min\033[0m <float>  Minimum ship brightness multiplier (0..1) \033[90m[0.2]\033[0m\n"
            "  \033[33m-bx, --brightness-max\033[0m <float>  Maximum ship brightness multiplier (0..1) \033[90m[1.0]\033[0m\n"
            "  \033[33m-b,  --bold\033[0m <float>            Probability a ship is bold (0..1)       \033[90m[0.25]\033[0m\n"
            "  \033[33m-x\033[0m <int>                       Left column of drawing region           \033[90m[0]\033[0m\n"
            "  \033[33m-y\033[0m <int>                       Top row of drawing region               \033[90m[0]\033[0m\n"
            "  \033[33m-w,  --width\033[0m <int|auto>        Width of region (auto = full terminal)  \033[90m[auto]\033[0m\n"
            "  \033[33m-h,  --height\033[0m <int|auto>       Height of region (auto = full terminal) \033[90m[auto]\033[0m\n"
            "  \033[33m-S,  --screensaver\033[0m             Exit program on any key press           \033[90m[off]\033[0m\n"
            "  \033[33m-bl, --block\033[0m                   Block termination (killed from outside) \033[90m[off]\033[0m\n"
            "  \033[33m-i,  --info\033[0m                    Show live FPS and Total ships overlay   \033[90m[off]\033[0m\n"
            "  \033[33m-s,  --socket\033[0m <path>           Unix-domain socket for runtime control\n"
            "       \033[33m--noalt\033[0m                   Do not switch to the alternate screen\n"
            "       \033[33m--help\033[0m                    Show this help and exit\n\n"
            "\033[1;35mExamples:\033[0m\n"
            "  \033[90m# Screensaver with info overlay enabled:\033[0m\n"
            "  \033[36mshiptext -S -i -C randombright -bm 0.3 -bx 1.0 -d both\033[0m\n\n"
            "  \033[90m# Render inside a bounded box without clearing the rest of the terminal:\033[0m\n"
            "  \033[36mshiptext --noalt -x 5 -y 2 -w 70 -h 15 -r 20 -C cyan\033[0m\n\n"
            "Press \033[1mQ\033[0m / \033[1mq\033[0m / \033[1mEsc\033[0m to quit (or any key in \033[33m--screensaver\033[0m mode).\n";
    }

    // Parse key=value pairs from a configuration file
    bool loadFromFile(const std::string& path) {
        std::ifstream in(path);
        if (!in) {
            std::cerr << "Error: cannot open config file: " << path << "\n";
            return false;
        }
        std::string line;
        int lineNo = 0;
        while (std::getline(in, line)) {
            ++lineNo;
            auto hash = line.find('#');
            if (hash != std::string::npos) line.erase(hash);
            auto start = line.find_first_not_of(" \t\r\n");
            if (start == std::string::npos) continue;
            auto end = line.find_last_not_of(" \t\r\n");
            line = line.substr(start, end - start + 1);

            auto eq = line.find('=');
            if (eq == std::string::npos) {
                std::cerr << "Warning: bad line " << lineNo << " in config\n";
                continue;
            }
            std::string key = toLower(line.substr(0, eq));
            std::string val = line.substr(eq + 1);
            auto vs = val.find_first_not_of(" \t");
            auto ve = val.find_last_not_of(" \t");
            if (vs == std::string::npos) continue;
            val = val.substr(vs, ve - vs + 1);

            if (!applyKeyValue(key, val)) {
                std::cerr << "Warning: unknown/invalid option on line "
                          << lineNo << ": " << key << "\n";
            }
        }
        return true;
    }

    // Apply a single configuration setting (used by CLI, config file, and socket)
    bool applyKeyValue(const std::string& key, const std::string& val) {
        if (key == "fps" || key == "f") {
            int v;
            if (!parseInt(val, v) || v < 1 || v > 1000) return false;
            fps = static_cast<double>(v);
            return true;
        }
        if (key == "spawnrate" || key == "r") {
            int v;
            if (!parseInt(val, v) || v < 0) return false;
            spawnRate = static_cast<double>(v);
            return true;
        }
        if (key == "lifetime" || key == "l") {
            double v;
            if (!parseDouble(val, v) || v <= 0.0) return false;
            lifetime = v;
            return true;
        }
        if (key == "lifetime-random" || key == "lr" || key == "lifetimerandom") {
            double v;
            if (!parseDouble(val, v) || v < 0.0) return false;
            lifetimeRandom = v;
            return true;
        }
        if (key == "direction" || key == "d") {
            std::string v = toLower(val);
            if (v == "left")       direction = Direction::Left;
            else if (v == "right") direction = Direction::Right;
            else if (v == "both")  direction = Direction::Both;
            else return false;
            return true;
        }
        if (key == "easing" || key == "e") {
            std::string v = toLower(val);
            if (v == "linear")                         easing = EasingKind::Linear;
            else if (v == "cubic")                     easing = EasingKind::Cubic;
            else if (v == "quad")                      easing = EasingKind::Quad;
            else if (v == "exponential" || v == "exp") easing = EasingKind::Exponential;
            else if (v == "sine" || v == "sin")        easing = EasingKind::Sine;
            else return false;
            return true;
        }
        if (key == "easing-type" || key == "et" || key == "easingtype") {
            std::string v = toLower(val);
            if (v == "in")                          easingType = EasingType::In;
            else if (v == "out")                    easingType = EasingType::Out;
            else if (v == "inout" || v == "in-out") easingType = EasingType::InOut;
            else return false;
            return true;
        }
        if (key == "fade-in" || key == "fi" || key == "fadein") {
            double v;
            if (!parseDouble(val, v) || v < 0.0 || v > 1.0) return false;
            fadeIn = v;
            return true;
        }
        if (key == "fade-out" || key == "fo" || key == "fadeout") {
            double v;
            if (!parseDouble(val, v) || v < 0.0 || v > 1.0) return false;
            fadeOut = v;
            return true;
        }
        if (key == "color" || key == "c" || key == "C") {
            colorMode = toLower(val);
            return true;
        }
        if (key == "brightness-type" || key == "brightnesstype" || key == "bt") {
            std::string v = toLower(val);
            if (v == "distance" || v == "random") {
                brightnessType = v;
                return true;
            }
            return false;
        }
        if (key == "brightness-min" || key == "bm" || key == "brightnessmin") {
            double v;
            if (!parseDouble(val, v) || v < 0.0 || v > 1.0) return false;
            brightnessMin = v;
            return true;
        }
        if (key == "brightness-max" || key == "bx" || key == "brightnessmax") {
            double v;
            if (!parseDouble(val, v) || v < 0.0 || v > 1.0) return false;
            brightnessMax = v;
            return true;
        }
        if (key == "bold" || key == "b") {
            double v;
            if (!parseDouble(val, v) || v < 0.0 || v > 1.0) return false;
            boldChance = v;
            return true;
        }
        if (key == "x") {
            int v;
            if (!parseInt(val, v) || v < 0) return false;
            originX = v;
            return true;
        }
        if (key == "y") {
            int v;
            if (!parseInt(val, v) || v < 0) return false;
            originY = v;
            return true;
        }
        if (key == "width" || key == "w") {
            if (toLower(val) == "auto") { regionW = 0; return true; }
            int v;
            if (!parseInt(val, v) || v <= 0) return false;
            regionW = v;
            return true;
        }
        if (key == "height" || key == "h") {
            if (toLower(val) == "auto") { regionH = 0; return true; }
            int v;
            if (!parseInt(val, v) || v <= 0) return false;
            regionH = v;
            return true;
        }
        if (key == "socket" || key == "s") {
            socketPath = val;
            return true;
        }
        if (key == "noalt") {
            std::string v = toLower(val);
            noAltScreen = (v == "1" || v == "true" || v == "yes" || v.empty());
            return true;
        }
        if (key == "screensaver" || key == "ss" || key == "S") {
            std::string v = toLower(val);
            screensaver = (v == "1" || v == "true" || v == "yes" || v.empty());
            return true;
        }
        if (key == "block" || key == "bl") {
            std::string v = toLower(val);
            block = (v == "1" || v == "true" || v == "yes" || v.empty());
            return true;
        }
        if (key == "info" || key == "i") {
            std::string v = toLower(val);
            showInfo = (v == "1" || v == "true" || v == "yes" || v.empty());
            return true;
        }
        return false;
    }
};

