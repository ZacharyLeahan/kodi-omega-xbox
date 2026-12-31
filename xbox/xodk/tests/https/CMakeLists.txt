# SPDX-License-Identifier: MIT
cmake_minimum_required(VERSION 3.20)
project(omega_https_probe LANGUAGES CXX)
option(KODI_XEMU_RDRAND "Use the xemu-only host entropy adapter" OFF)
add_executable(probe probe.cpp)
target_compile_features(probe PRIVATE cxx_std_20)
if(KODI_XEMU_RDRAND)
  include(XemuEntropy.cmake)
  xodk_xemu_entropy(probe)
  target_compile_definitions(probe PRIVATE OMEGA_TEST_RDRAND)
endif()
foreach(name IN ITEMS xodk c++ c++abi unwind c clang_rt.builtins)
  target_link_libraries(probe PRIVATE "${XODK_SDK}/lib/lib${name}.a")
endforeach()
add_custom_command(TARGET probe POST_BUILD
  COMMAND "${CMAKE_COMMAND}" -E make_directory xiso
  COMMAND "${CMAKE_COMMAND}" -E copy "${XODK_SDK}/share/certificates/mozilla_ca_bundle.pem" xiso/ca_bundle.pem
  COMMAND "${XODK_SDK}/bin/cxbe" -OUT:xiso/default.xbe "-TITLE:Omega HTTPS Check" -LIMIT64MB:no "$<TARGET_FILE:probe>"
  VERBATIM)
