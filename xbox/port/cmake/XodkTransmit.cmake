# SPDX-License-Identifier: GPL-2.0-or-later
# Only for the verified Windows v0.1.16-BETA archive checked by codecs/build.py.
# Keep XODK's original MIT notice in the generated source. See XODK-UPSTREAM-CANDIDATES.md.
function(kodi_xodk_transmit target)
  option(KODI_XODK_TX_HANDOFF "Serialize NIC descriptor publication with completion on the original Xbox" ON)
  if(NOT KODI_XODK_TX_HANDOFF)
    return()
  endif()

  set(driver "${XODK_SOURCE}/src/network/nic/nic.cpp")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${driver}")
  file(READ "${driver}" source)
  string(REPLACE "\r\n" "\n" source "${source}")
  string(SHA256 digest "${source}")
  if(NOT digest STREQUAL "203b7c1acfc7b268c6be8f5623e6f18ca900c4a792d2c7f3ce9554e44f84d45c")
    message(FATAL_ERROR "Review XODK's NIC handoff or disable KODI_XODK_TX_HANDOFF for a stock-driver control")
  endif()

  # A TX completion DPC can retire a buffer as soon as the pending count
  # rises, before the producer sets VALID. Use the same single-CPU exclusion
  # as XODK's shared_card.cpp. Reserve, pin and populate at the normal IRQL.
  set(publish [=[    transmitPending += count;
    transmitRing[first].flags |= TRANSMIT_VALID;
    Register(REGISTER_TRANSFER_CONTROL) = TRANSFER_KICK;]=])
  string(REPLACE "${publish}"
    "    const KIRQL prior = KeRaiseIrqlToDpcLevel();\n${publish}\n    KfLowerIrql(prior);"
    guarded "${source}")
  if(guarded STREQUAL source)
    message(FATAL_ERROR "Missing XODK TX publication point")
  endif()
  set(output "${CMAKE_CURRENT_BINARY_DIR}/omega-nic.cpp")
  file(CONFIGURE OUTPUT "${output}" CONTENT "${guarded}" @ONLY NEWLINE_STYLE UNIX)
  # One object before libxodk.a. No modification to the SDK or other titles.
  add_library(kodi_xodk_transmit OBJECT "${output}")
  set_target_properties(kodi_xodk_transmit PROPERTIES CXX_STANDARD 23 CXX_EXTENSIONS ON)
  target_sources(${target} PRIVATE $<TARGET_OBJECTS:kodi_xodk_transmit>)
endfunction()
