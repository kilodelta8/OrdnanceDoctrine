#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: CMakeLists.txt
# @description: CMake build definition for the C++20 OrdnanceBus knowledge handler static library (ordnance_knowledge_bus) and its CTest unit test executable.
# @andMore: License: GPL-3.0; Dependencies: CMake >= 3.16, C++20 compiler (g++/clang++); Target: arm64 (RPi 5) / x86_64 (Ubuntu) / macOS; Usage: cmake -S ordnanced -B ordnanced/build && cmake --build ordnanced/build.
#==========================================
cmake_minimum_required(VERSION 3.16)
project(ordnanced_knowledge LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(ordnance_knowledge_bus STATIC
    src/knowledge_handler.cpp
)
target_include_directories(ordnance_knowledge_bus PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)
target_compile_options(ordnance_knowledge_bus PRIVATE -Wall -Wextra -Wpedantic)

enable_testing()
add_executable(test_knowledge_handler
    tests/test_knowledge_handler.cpp
)
target_link_libraries(test_knowledge_handler PRIVATE ordnance_knowledge_bus)
add_test(NAME knowledge_handler_unit COMMAND test_knowledge_handler)
