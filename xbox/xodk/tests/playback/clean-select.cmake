# SPDX-License-Identifier: GPL-2.0-or-later
# Copy next to cabc.cmake in the isolated build. Select queue-clean.patch first.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  if(KODI_XEMU_RDRAND OR KODI_YOUTUBE_TRACE OR KODI_YOUTUBE_HARDWARE_TEST)
    message(FATAL_ERROR "Use this selector only for an uninstrumented physical Xbox trial")
  endif()
  include("${CMAKE_CURRENT_LIST_DIR}/cabc.cmake")
  function(enable_playback_selection)
    set_property(SOURCE "${XBOX_WEB_DIR}/rpc.cpp" xbmc/cores/XboxMP4.cpp
                 APPEND PROPERTY COMPILE_DEFINITIONS OMEGA_YOUTUBE_TRACE)
  endfunction()
  cmake_language(DEFER CALL enable_playback_selection)
endif()
