# SPDX-License-Identifier: GPL-2.0-or-later
# Call from the optimized XODK Release branch after adding XboxHttpFile.cpp.
function(kodi_xodk_lan target)
  if(NOT KODI_XODK OR NOT CMAKE_BUILD_TYPE STREQUAL "Release" OR CMAKE_CONFIGURATION_TYPES)
    return()
  endif()

  set_property(SOURCE xbmc/filesystem/XboxHttpFile.cpp APPEND PROPERTY
               COMPILE_DEFINITIONS KODI_XODK_LAN_BATCH=1)

  # This is an application object. Other titles keep the unmodified SDK.
  # Re-evaluate the pin when SDK files change under a cached build tree.
  set(module "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/../lib/xodk-lwip")
  set(stock "${XODK_SDK}/lib/libxodk.a")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
               "${module}/source.sha256" "${stock}")
  file(SHA256 "${stock}" archive)
  if(NOT archive STREQUAL "53289d2e7bc3aced71d969d1be7cbb7740b08b1fca5da4409aa4cf0ac82450ed")
    message(STATUS "Unrecognized XODK archive. Keeping the SDK checksum.")
    return()
  endif()

  file(STRINGS "${module}/source.sha256" files)
  foreach(row IN LISTS files)
    string(SUBSTRING "${row}" 0 64 expected)
    string(SUBSTRING "${row}" 66 -1 relative)
    set(source "${XODK_SOURCE}/${relative}")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${source}")
    if(NOT EXISTS "${source}")
      message(STATUS "Missing ${relative}. Keeping the SDK checksum.")
      return()
    endif()
    file(READ "${source}" contents)
    string(REPLACE "\r\n" "\n" contents "${contents}")
    string(SHA256 actual "${contents}")
    if(NOT actual STREQUAL expected)
      message(STATUS "Unrecognized ${relative}. Keeping the SDK checksum.")
      return()
    endif()
  endforeach()

  # Keep lwIP configuration local to this translation unit. The ordinary
  # toolchain supplies i686, Pentium III and the SDK and runtime include paths.
  add_library(kodi_xodk_checksum OBJECT "${XODK_SOURCE}/third_party/lwip/src/core/inet_chksum.c")
  set_target_properties(kodi_xodk_checksum PROPERTIES C_STANDARD 17 C_EXTENSIONS ON)
  target_include_directories(kodi_xodk_checksum SYSTEM PRIVATE
                             "${XODK_SOURCE}/src/network/lwip_port/include"
                             "${XODK_SOURCE}/third_party/lwip/src/include")
  target_compile_options(kodi_xodk_checksum PRIVATE
                         -UMEMP_NUM_NETBUF -UMEMP_NUM_NETCONN -mno-stackrealign
                         -fno-auto-import -include "${module}/payload.h")
  target_sources(${target} PRIVATE $<TARGET_OBJECTS:kodi_xodk_checksum>)
endfunction()
