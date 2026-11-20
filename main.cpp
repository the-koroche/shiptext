/**
 * shiptext - Terminal ASCII ship animation (Linux only)
 *
 * Build:
 *   g++ -std=c++17 -O2 -o shiptext ships.cpp
 *
 * Exit with Q / q / Esc (or any key in --screensaver mode).
 */

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <random>
#include <signal.h>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include <fcntl.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <termios.h>
#include <unistd.h>

using Clock = std::chrono::steady_clock;

// ---------------------------------------------------------------------------
// Utilities
// ---------------------------------------------------------------------------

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

static std::string toLower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

// Strict string-to-double parser (rejects trailing garbage)
static bool parseDouble(const std::string& s, double& out) {
    try {
        size_t idx = 0;
        out = std::stod(s, &idx);
        return idx == s.size();
    } catch (...) {
        return false;
    }
}

// Strict string-to-int parser
static bool parseInt(const std::string& s, int& out) {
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
// Configuration
// ---------------------------------------------------------------------------

enum class Direction  { Left, Right, Both };
enum class EasingKind { Linear, Cubic, Quad, Exponential, Sine };
enum class EasingType { In, Out, InOut };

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

// ---------------------------------------------------------------------------
// Easing Curves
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

class Terminal {
public:
    Terminal(bool useAltScreen, bool screensaverMode, bool blockMode)
        : useAlt_(useAltScreen), screensaver_(screensaverMode), block_(blockMode) {
        if (tcgetattr(STDIN_FILENO, &oldTerm_) == 0) {
            termios newt = oldTerm_;
            newt.c_lflag &= ~(ICANON | ECHO); // Non-blocking raw key reads
            newt.c_cc[VMIN]  = 0;
            newt.c_cc[VTIME] = 0;
            if (block_) {
                newt.c_lflag &= ~ISIG; // Disable Ctrl+C / Ctrl+\ terminal signals
            }
            tcsetattr(STDIN_FILENO, TCSANOW, &newt);
            configured_ = true;
        }

        std::cout << "\033[?25l" << std::flush; // Hide cursor

        if (useAlt_) {
            std::cout << "\033[?1049h\033[2J\033[H" << std::flush; // Switch to alt screen
        }
    }

    ~Terminal() {
        std::cout << "\033[0m\033[?25h" << std::flush; // Restore cursor & styles
        if (useAlt_) {
            std::cout << "\033[?1049l" << std::flush; // Return to main screen
        }
        if (configured_) {
            tcsetattr(STDIN_FILENO, TCSANOW, &oldTerm_);
        }
    }

    // Query live terminal dimensions
    void size(int& width, int& height) const {
        winsize ws{};
        if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) == 0 &&
            ws.ws_col > 0 && ws.ws_row > 0) {
            width  = ws.ws_col;
            height = ws.ws_row;
            return;
        }
        width  = 80;
        height = 24;
    }

    // Check keyboard input for quit triggers
    bool shouldQuit() const {
        if (block_) return false; // Never quit on user input in block mode

        char ch;
        if (read(STDIN_FILENO, &ch, 1) > 0) {
            if (screensaver_) return true; // Any key exits screensaver
            return ch == 'q' || ch == 'Q' || ch == 27;
        }
        return false;
    }

private:
    termios oldTerm_{};
    bool    configured_  = false;
    bool    useAlt_      = true;
    bool    screensaver_ = false;
    bool    block_       = false;
};

// ---------------------------------------------------------------------------
// Unix Domain Control Socket
// ---------------------------------------------------------------------------

class ControlSocket {
public:
    explicit ControlSocket(const std::string& path) : path_(path) {
        if (path_.empty()) return;

        listenFd_ = ::socket(AF_UNIX, SOCK_STREAM, 0);
        if (listenFd_ < 0) {
            std::cerr << "Warning: cannot create control socket\n";
            return;
        }

        int flags = fcntl(listenFd_, F_GETFL, 0);
        fcntl(listenFd_, F_SETFL, flags | O_NONBLOCK);

        sockaddr_un addr{};
        addr.sun_family = AF_UNIX;
        if (path_.size() >= sizeof(addr.sun_path)) {
            std::cerr << "Warning: socket path too long\n";
            close(listenFd_);
            listenFd_ = -1;
            return;
        }
        std::strncpy(addr.sun_path, path_.c_str(), sizeof(addr.sun_path) - 1);
        ::unlink(path_.c_str());

        if (bind(listenFd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) < 0 ||
            listen(listenFd_, 4) < 0) {
            std::cerr << "Warning: cannot bind/listen on control socket\n";
            close(listenFd_);
            listenFd_ = -1;
            return;
        }
        active_ = true;
    }

    ~ControlSocket() {
        if (clientFd_ >= 0) close(clientFd_);
        if (listenFd_ >= 0) close(listenFd_);
        if (!path_.empty()) ::unlink(path_.c_str());
    }

    // Non-blocking poll for newline-terminated commands
    bool poll(std::string& cmd) {
        if (!active_) return false;

        if (clientFd_ < 0) {
            int fd = accept(listenFd_, nullptr, nullptr);
            if (fd >= 0) {
                int flags = fcntl(fd, F_GETFL, 0);
                fcntl(fd, F_SETFL, flags | O_NONBLOCK);
                clientFd_ = fd;
                buf_.clear();
            }
        }
        if (clientFd_ < 0) return false;

        char tmp[256];
        ssize_t n = read(clientFd_, tmp, sizeof(tmp));
        if (n > 0) {
            buf_.append(tmp, n);
        } else if (n == 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK)) {
            close(clientFd_);
            clientFd_ = -1;
            buf_.clear();
            return false;
        }

        auto pos = buf_.find('\n');
        if (pos == std::string::npos) return false;

        cmd = buf_.substr(0, pos);
        if (!cmd.empty() && cmd.back() == '\r') cmd.pop_back();
        buf_.erase(0, pos + 1);
        return true;
    }

    void reply(const std::string& msg) {
        if (clientFd_ < 0) return;
        std::string out = msg + "\n";
        (void)write(clientFd_, out.data(), out.size());
    }

private:
    std::string path_;
    int         listenFd_ = -1;
    int         clientFd_ = -1;
    std::string buf_;
    bool        active_ = false;
};

// ---------------------------------------------------------------------------
// ASCII Ship Sprites
// ---------------------------------------------------------------------------

static const std::vector<std::string> kShipsRight = {
    "=>", "->", ">=", ">-", "-=>", ">>", ")=>", ")==}",
    ">=]", "|=>", "H=}", "<=>", "]==>", "[=>", "}=>>",
    "O=>", "D=>", "P=>", "X=>", "Q=>", "/=>", "\\=>",
    "|->", "==>>", "<==>", "}=}", "]-=>", "(:=>", "I==>"
};

static const std::vector<std::string> kShipsLeft = {
    "<=", "<-", "=<", "-<", "<=-", "<<", "<=(", "{==(",
    "[<=", "<=|", "{=H", "<=>", "<==[", "]<=", "<<={",
    "<=O", "<=D", "<=P", "<=X", "<=Q", "<=\\", "<=/",
    "<-|", "<<==", "<==>", "{={", "<=-[", "<=:)", "<==I"
};

// ---------------------------------------------------------------------------
// Screen Buffer Cell
// ---------------------------------------------------------------------------

struct Cell {
    char ch   = ' ';
    int  r    = 0, g = 0, b = 0;
    bool bold = false;
};

// ---------------------------------------------------------------------------
// Main Entry Point
// ---------------------------------------------------------------------------

int main(int argc, char* argv[]) {
    Config cfg;

    // Pass 1: Check --help and --config first so CLI args override file settings
    std::string configPath;
    bool showHelp = false;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--help") {
            showHelp = true;
        } else if (a == "-c" || a == "--config") {
            if (i + 1 < argc) configPath = argv[++i];
            else {
                std::cerr << "Error: --config requires a path\n";
                return 1;
            }
        }
    }

    if (showHelp) {
        Config::printHelp();
        return 0;
    }

    if (!configPath.empty() && !cfg.loadFromFile(configPath))
        return 1;

    // Pass 2: Parse all CLI flags
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= argc) return {};
            return argv[++i];
        };

        if (arg == "-c" || arg == "--config") { next(); continue; }
        if (arg == "--help") continue;

        // Boolean flags without arguments
        if (arg == "--noalt") {
            cfg.noAltScreen = true;
            continue;
        }
        if (arg == "-S" || arg == "--screensaver") {
            cfg.screensaver = true;
            continue;
        }
        if (arg == "-bl" || arg == "--block") {
            cfg.block = true;
            continue;
        }
        if (arg == "-i" || arg == "--info") {
            cfg.showInfo = true;
            continue;
        }

        // Key-value options
        std::string key;
        if      (arg == "-f"  || arg == "--fps")             key = "fps";
        else if (arg == "-r"  || arg == "--spawnrate")       key = "spawnrate";
        else if (arg == "-l"  || arg == "--lifetime")        key = "lifetime";
        else if (arg == "-lr" || arg == "--lifetime-random") key = "lifetime-random";
        else if (arg == "-d"  || arg == "--direction")       key = "direction";
        else if (arg == "-e"  || arg == "--easing")          key = "easing";
        else if (arg == "-et" || arg == "--easing-type")     key = "easing-type";
        else if (arg == "-fi" || arg == "--fade-in")         key = "fade-in";
        else if (arg == "-fo" || arg == "--fade-out")        key = "fade-out";
        else if (arg == "-C"  || arg == "--color")           key = "color";
        else if (arg == "-bt" || arg == "--brightness-type") key = "brightness-type";
        else if (arg == "-bm" || arg == "--brightness-min")  key = "brightness-min";
        else if (arg == "-bx" || arg == "--brightness-max")  key = "brightness-max";
        else if (arg == "-b"  || arg == "--bold")            key = "bold";
        else if (arg == "-x")                                key = "x";
        else if (arg == "-y")                                key = "y";
        else if (arg == "-w"  || arg == "--width")           key = "width";
        else if (arg == "-h"  || arg == "--height")          key = "height";
        else if (arg == "-s"  || arg == "--socket")          key = "socket";
        else {
            std::cerr << "Error: unknown option '" << arg << "'\n";
            std::cerr << "Use --help for usage.\n";
            return 1;
        }

        std::string val = next();
        if (val.empty()) {
            std::cerr << "Error: option " << arg << " requires a value\n";
            return 1;
        }
        if (!cfg.applyKeyValue(key, val)) {
            std::cerr << "Error: invalid value for " << arg << ": " << val << "\n";
            return 1;
        }
    }

    // Ignore termination signals when --block is active
    if (cfg.block) {
        signal(SIGINT,  SIG_IGN);
        signal(SIGTERM, SIG_IGN);
        signal(SIGHUP,  SIG_IGN);
        signal(SIGQUIT, SIG_IGN);
    }

    Terminal term(!cfg.noAltScreen, cfg.screensaver, cfg.block);
    EaseFn ease = selectEasing(cfg.easing, cfg.easingType);
    ControlSocket control(cfg.socketPath);

    std::vector<Ship> ships;
    auto previous = Clock::now();
    double spawnTimer = 0.0;
    bool paused = false;

    // FPS calculation state variables
    auto fpsTimer = Clock::now();
    int frameCount = 0;
    double currentFps = cfg.fps;

    while (true) {
        if (term.shouldQuit()) break;

        // Process runtime IPC commands over Unix socket
        std::string cmd;
        while (control.poll(cmd)) {
            std::string lower = toLower(cmd);
            std::istringstream iss(lower);
            std::string action;
            iss >> action;

            if (action == "quit" || action == "exit") {
                control.reply("OK quitting");
                goto shutdown;
            }
            if (action == "pause") {
                paused = true;
                control.reply("OK paused");
                continue;
            }
            if (action == "resume") {
                paused = false;
                control.reply("OK resumed");
                continue;
            }
            if (action == "status") {
                std::ostringstream oss;
                oss << "OK fps=" << cfg.fps
                    << " spawnrate=" << cfg.spawnRate
                    << " lifetime=" << cfg.lifetime
                    << " direction="
                    << (cfg.direction == Direction::Left ? "left" :
                        cfg.direction == Direction::Right ? "right" : "both")
                    << " color=" << cfg.colorMode
                    << " brightness-type=" << cfg.brightnessType
                    << " brightness-min=" << cfg.brightnessMin
                    << " brightness-max=" << cfg.brightnessMax
                    << " ships=" << ships.size()
                    << " paused=" << (paused ? "yes" : "no")
                    << " screensaver=" << (cfg.screensaver ? "yes" : "no")
                    << " block=" << (cfg.block ? "yes" : "no")
                    << " info=" << (cfg.showInfo ? "yes" : "no");
                control.reply(oss.str());
                continue;
            }
            if (action == "set") {
                std::string key, val;
                iss >> key >> val;
                if (key.empty() || val.empty()) {
                    control.reply("ERR usage: set <key> <value>");
                    continue;
                }
                if (cfg.applyKeyValue(key, val)) {
                    ease = selectEasing(cfg.easing, cfg.easingType);
                    control.reply("OK " + key + "=" + val);
                } else {
                    control.reply("ERR invalid set " + key + " " + val);
                }
                continue;
            }
            if (action == "help") {
                control.reply("OK commands: status | pause | resume | set <key> <value> | quit");
                continue;
            }
            control.reply("ERR unknown command (try help)");
        }

        auto now = Clock::now();
        double dt = std::chrono::duration<double>(now - previous).count();
        previous = now;
        dt = std::min(dt, 0.1); // Clamp delta time to avoid huge jumps after sleep

        // Measure actual rendered FPS every second
        frameCount++;
        auto fpsElapsed = std::chrono::duration<double>(now - fpsTimer).count();
        if (fpsElapsed >= 1.0) {
            currentFps = static_cast<double>(frameCount) / fpsElapsed;
            frameCount = 0;
            fpsTimer = now;
        }

        if (paused) {
            std::this_thread::sleep_for(std::chrono::milliseconds(40));
            continue;
        }

        int termW = 80, termH = 24;
        term.size(termW, termH);

        // Clamp drawing region within terminal boundaries
        int originX = std::max(0, cfg.originX);
        int originY = std::max(0, cfg.originY);
        int width   = (cfg.regionW > 0) ? cfg.regionW : termW;
        int height  = (cfg.regionH > 0) ? cfg.regionH : termH;
        if (originX + width  > termW) width  = std::max(1, termW - originX);
        if (originY + height > termH) height = std::max(1, termH - originY);

        const bool fullScreen = (originX == 0 && originY == 0 &&
                                 width == termW && height == termH);

        // Spawn new ships based on spawnRate
        if (cfg.spawnRate > 0.0) {
            spawnTimer += dt;
            const double interval = 1.0 / cfg.spawnRate;
            while (spawnTimer >= interval) {
                spawnTimer -= interval;

                Ship s;
                s.lifetime = std::max(0.1,
                    cfg.lifetime + randDouble(-cfg.lifetimeRandom, cfg.lifetimeRandom));
                s.y        = randInt(0, std::max(0, height - 1));
                s.bold     = randDouble(0.0, 1.0) < cfg.boldChance;

                // Calculate brightness based on mode ('random' vs 'distance')
                if (cfg.brightnessType == "distance") {
                    double maxPossibleLife = cfg.lifetime + cfg.lifetimeRandom;
                    double minPossibleLife = std::max(0.01, cfg.lifetime - cfg.lifetimeRandom);
                    double lifeSpan = std::max(0.001, maxPossibleLife - minPossibleLife);
                    
                    // Longer lifetime -> farther distance -> lower brightness (mapped to brightnessMin at max possible lifetime)
                    double t = std::clamp((maxPossibleLife - s.lifetime) / lifeSpan, 0.0, 1.0);
                    s.brightness = cfg.brightnessMin + t * (cfg.brightnessMax - cfg.brightnessMin);
                } else {
                    s.brightness = randDouble(cfg.brightnessMin, cfg.brightnessMax);
                }

                if (cfg.direction == Direction::Left)       s.goRight = false;
                else if (cfg.direction == Direction::Right) s.goRight = true;
                else                                        s.goRight = randInt(0, 1) == 1;

                const auto& shapes = s.goRight ? kShipsRight : kShipsLeft;
                s.shape = shapes[randInt(0, static_cast<int>(shapes.size()) - 1)];

                if (cfg.colorMode == "random")
                    s.color = Color::randomFull();
                else if (cfg.colorMode == "randombright")
                    s.color = Color::randomBright();
                else
                    s.color = Color::fromName(cfg.colorMode);

                ships.push_back(std::move(s));
            }
        }

        // Update ship lifetimes and prune expired ships
        for (auto& s : ships) s.age += dt;
        ships.erase(std::remove_if(ships.begin(), ships.end(),
                    [](const Ship& s) { return s.age >= s.lifetime; }),
                    ships.end());

        // Rasterize ships into 2D character grid
        std::vector<std::vector<Cell>> region(height, std::vector<Cell>(width));

        for (const auto& s : ships) {
            if (s.y < 0 || s.y >= height) continue;

            double progress = std::clamp(s.age / s.lifetime, 0.0, 1.0);
            double eased    = ease(progress);

            const double travel = width + static_cast<double>(s.shape.size());
            double x = s.goRight
                ? eased * travel - static_cast<double>(s.shape.size())
                : (1.0 - eased) * travel - static_cast<double>(s.shape.size());

            // Calculate edge fade-in and fade-out alpha
            double alpha = 1.0;
            const double fadeInPx  = cfg.fadeIn  * width;
            const double fadeOutPx = cfg.fadeOut * width;

            if (fadeInPx > 0.0) {
                if (s.goRight) {
                    if (x < fadeInPx)
                        alpha = std::min(alpha, std::max(0.0, x / fadeInPx));
                } else {
                    double dist = width - (x + s.shape.size());
                    if (dist < fadeInPx)
                        alpha = std::min(alpha, std::max(0.0, dist / fadeInPx));
                }
            }
            if (fadeOutPx > 0.0) {
                if (s.goRight) {
                    double dist = width - (x + s.shape.size());
                    if (dist < fadeOutPx)
                        alpha = std::min(alpha, std::max(0.0, dist / fadeOutPx));
                } else {
                    if (x < fadeOutPx)
                        alpha = std::min(alpha, std::max(0.0, x / fadeOutPx));
                }
            }

            // Combine edge fade alpha with individual ship brightness
            Color col = s.color.scaled(alpha * s.brightness);
            const int px = static_cast<int>(std::floor(x));

            for (size_t i = 0; i < s.shape.size(); ++i) {
                int cx = px + static_cast<int>(i);
                if (cx >= 0 && cx < width) {
                    region[s.y][cx] = {
                        s.shape[i],
                        col.r, col.g, col.b,
                        s.bold && (col.r + col.g + col.b) > 128
                    };
                }
            }
        }

        // Render info overlay lines in the top-left corner if enabled
        if (cfg.showInfo && height >= 2 && width >= 20) {
            std::string fpsStr = "FPS " + std::to_string(static_cast<int>(std::round(currentFps)));
            std::string totalStr = "Total " + std::to_string(ships.size());

            // Draw FPS on row 0
            for (size_t i = 0; i < fpsStr.size() && static_cast<int>(i) < width; ++i) {
                region[0][i] = { fpsStr[i], 255, 255, 255, true };
            }
            // Draw Total on row 1
            for (size_t i = 0; i < totalStr.size() && static_cast<int>(i) < width; ++i) {
                region[1][i] = { totalStr[i], 255, 255, 255, true };
            }
        }

        // Build ANSI output buffer (minimizing redundant color escape codes)
        std::string frame;
        frame.reserve(static_cast<size_t>(width * height * 12));

        if (fullScreen) {
            frame += "\033[H";
            for (int y = 0; y < height; ++y) {
                int lastR = -1, lastG = -1, lastB = -1;
                bool lastBold = false;
                for (int x = 0; x < width; ++x) {
                    const Cell& c = region[y][x];
                    if (c.r != lastR || c.g != lastG || c.b != lastB || c.bold != lastBold) {
                        frame += "\033[38;2;" + std::to_string(c.r) + ";" +
                                 std::to_string(c.g) + ";" + std::to_string(c.b) + "m";
                        frame += c.bold ? "\033[1m" : "\033[22m";
                        lastR = c.r; lastG = c.g; lastB = c.b; lastBold = c.bold;
                    }
                    frame += c.ch;
                }
                frame += (y < height - 1) ? "\033[0m\n" : "\033[0m";
            }
        } else {
            // Partial region draw: position cursor at each row without disturbing outside cells
            for (int y = 0; y < height; ++y) {
                frame += "\033[" + std::to_string(originY + y + 1) + ";" +
                         std::to_string(originX + 1) + "H";

                int lastR = -1, lastG = -1, lastB = -1;
                bool lastBold = false;
                for (int x = 0; x < width; ++x) {
                    const Cell& c = region[y][x];
                    if (c.r != lastR || c.g != lastG || c.b != lastB || c.bold != lastBold) {
                        frame += "\033[38;2;" + std::to_string(c.r) + ";" +
                                 std::to_string(c.g) + ";" + std::to_string(c.b) + "m";
                        frame += c.bold ? "\033[1m" : "\033[22m";
                        lastR = c.r; lastG = c.g; lastB = c.b; lastBold = c.bold;
                    }
                    frame += c.ch;
                }
                frame += "\033[0m";
            }
        }

        std::cout << frame << std::flush;

        std::this_thread::sleep_for(
            std::chrono::duration<double>(1.0 / std::max(1.0, cfg.fps)));
    }

shutdown:
    return 0;
}