cmake_minimum_required(VERSION 3.20)
project(opendrive_mcp_server LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(FetchContent)

set(OPENDRIVE_BUILD_TESTS OFF CACHE BOOL "Do not build libOpenDRIVE tests" FORCE)

if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/third_party/libOpenDRIVE/CMakeLists.txt")
    add_subdirectory(third_party/libOpenDRIVE)
else()
    FetchContent_Declare(
        libOpenDRIVE
        GIT_REPOSITORY https://github.com/pageldev/libOpenDRIVE.git
        GIT_TAG main
    )
    FetchContent_MakeAvailable(libOpenDRIVE)
endif()

add_subdirectory(cpp/opendrive_tools)
