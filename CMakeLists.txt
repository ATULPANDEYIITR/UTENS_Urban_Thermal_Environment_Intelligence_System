cmake_minimum_required(VERSION 3.20)

project(UTENS_Urban_Thermal_Environment_Intelligence_System VERSION 1.0.1 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(utens-heat-index main.cpp)
target_compile_options(utens-heat-index PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang>:-Wall;-Wextra;-Wpedantic;-Wconversion>
)

include(CTest)
if(BUILD_TESTING)
    add_test(NAME cpp_help COMMAND utens-heat-index --help)
    add_test(NAME cpp_valid_input COMMAND utens-heat-index --air-temp-c 38 --humidity-pct 60)
    set_tests_properties(cpp_valid_input PROPERTIES PASS_REGULAR_EXPRESSION "heat_index_c")

    add_test(NAME cpp_rejects_out_of_range COMMAND utens-heat-index --air-temp-c 81 --humidity-pct 60)
    set_tests_properties(cpp_rejects_out_of_range PROPERTIES WILL_FAIL TRUE)

    add_test(NAME cpp_rejects_non_finite COMMAND utens-heat-index --air-temp-c nan --humidity-pct 60)
    set_tests_properties(cpp_rejects_non_finite PROPERTIES WILL_FAIL TRUE)

    add_test(NAME cpp_rejects_duplicate_option COMMAND utens-heat-index --air-temp-c 38 --air-temp-c 39)
    set_tests_properties(cpp_rejects_duplicate_option PROPERTIES WILL_FAIL TRUE)

    add_test(NAME cpp_rejects_unknown_option COMMAND utens-heat-index --unknown 38 --humidity-pct 60)
    set_tests_properties(cpp_rejects_unknown_option PROPERTIES WILL_FAIL TRUE)
endif()
