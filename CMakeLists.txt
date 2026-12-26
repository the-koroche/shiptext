cmake_minimum_required(VERSION 3.20)

project(shiptext VERSION 1.0.0 LANGUAGES CXX)

add_executable(shiptext
    src/main.cpp
    src/rendering/renderer.cpp
)

target_compile_features(shiptext PRIVATE cxx_std_20)
target_include_directories(shiptext PRIVATE src)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(shiptext PRIVATE -Wall -Wextra -Wpedantic)
endif()
