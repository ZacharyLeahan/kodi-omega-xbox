# SPDX-License-Identifier: GPL-2.0-or-later
# Optional CMAKE_PROJECT_INCLUDE for one disposable build. No other objects injected.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  if(DEFINED OMEGA_SURFACE_BASE AND NOT OMEGA_SURFACE_BASE STREQUAL "")
    include("${OMEGA_SURFACE_BASE}")
  endif()
  function(add_omega_video_upload)
    target_sources(xbmc PRIVATE "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/texture.o")
  endfunction()
  cmake_language(DEFER CALL add_omega_video_upload)
endif()
