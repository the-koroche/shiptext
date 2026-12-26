#pragma once
#include "rendering/cell.hpp"
#include <vector>
void renderFrame(int originX, int originY, int width, int height, bool fullScreen,
                 const std::vector<std::vector<Cell>>& region);
