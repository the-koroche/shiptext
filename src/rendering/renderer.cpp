#include "rendering/renderer.hpp"
#include <iostream>
#include <string>
void renderFrame(int originX, int originY, int width, int height, bool fullScreen,
                 const std::vector<std::vector<Cell>>& region) {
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
}
