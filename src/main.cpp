#include "animation/animation.hpp"
#include "config/config.hpp"
#include "control/control_socket.hpp"
#include "rendering/renderer.hpp"
#include "terminal/terminal.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <csignal>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
using Clock = std::chrono::steady_clock;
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

                renderFrame(originX, originY, width, height, fullScreen, region);

        std::this_thread::sleep_for(
            std::chrono::duration<double>(1.0 / std::max(1.0, cfg.fps)));
    }

shutdown:
    return 0;
}