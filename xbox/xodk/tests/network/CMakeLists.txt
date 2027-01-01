# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.20)
project(omega_range_load LANGUAGES CXX)

option(LOAD_CPU "Keep two normal-priority workers runnable" ON)
option(SERIAL_RANGES "Serialize requests and prioritize the readers" OFF)
set(JSON_INCLUDE_DIR "" CACHE PATH "Directory containing nlohmann/json.hpp")
if(NOT EXISTS "${JSON_INCLUDE_DIR}/nlohmann/json.hpp")
  message(FATAL_ERROR "Set JSON_INCLUDE_DIR to the nlohmann_json 3.12 include directory")
endif()

# Instrument the pinned driver only in this standalone target. Do not change the SDK.
set(driver "${XODK_SOURCE}/src/network/nic/nic.cpp")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${driver}")
file(READ "${driver}" source)
string(REPLACE "\r\n" "\n" source "${source}")
string(SHA256 digest "${source}")
if(NOT digest STREQUAL "203b7c1acfc7b268c6be8f5623e6f18ca900c4a792d2c7f3ce9554e44f84d45c")
  message(FATAL_ERROR "Recheck the receive interrupt handler for this XODK revision")
endif()
string(REPLACE "void HandleInterrupts()" "std::atomic<unsigned> noBufferEvents{};\nvoid HandleInterrupts()" source "${source}")
string(REPLACE "if ((status & INTERRUPT_RECEIVE_NO_BUFFER) != 0)"
               "if (status & INTERRUPT_RECEIVE_NO_BUFFER) ++noBufferEvents;\n        if ((status & INTERRUPT_RECEIVE_NO_BUFFER) != 0)"
               source "${source}")
string(APPEND source "\nnamespace xodk::network::nic { unsigned NoBufferEvents() { return noBufferEvents.load(); } }\n")
file(CONFIGURE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/nic.cpp" CONTENT "${source}" @ONLY)

add_executable(probe main.cpp "${CMAKE_CURRENT_BINARY_DIR}/nic.cpp")
target_include_directories(probe PRIVATE "../../application/addons" "${JSON_INCLUDE_DIR}")
target_compile_features(probe PRIVATE cxx_std_23)
target_compile_definitions(probe PRIVATE LOAD_CPU=$<BOOL:${LOAD_CPU}> SERIAL_RANGES=$<BOOL:${SERIAL_RANGES}>)
foreach(name IN ITEMS xodk c++ c++abi unwind c clang_rt.builtins)
  target_link_libraries(probe PRIVATE "${XODK_SDK}/lib/lib${name}.a")
endforeach()
add_custom_command(TARGET probe POST_BUILD
  COMMAND "${CMAKE_COMMAND}" -E make_directory xiso
  COMMAND "${CMAKE_COMMAND}" -E copy "${XODK_SDK}/share/certificates/mozilla_ca_bundle.pem" xiso/ca_bundle.pem
  COMMAND "${XODK_SDK}/bin/cxbe" -OUT:xiso/default.xbe "-TITLE:Omega Range Load" -LIMIT64MB:no "$<TARGET_FILE:probe>"
  VERBATIM)
