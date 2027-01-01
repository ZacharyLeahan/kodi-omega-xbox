# SPDX-License-Identifier: GPL-2.0-or-later
# One switch owns the movie queue, GPU surface adapter and decoder objects.
# Never enable a new class layout for just one consumer of a shared header.
function(kodi_xodk_playback target)
  set(default OFF)
  if(CMAKE_BUILD_TYPE STREQUAL "Release" AND NOT CMAKE_CONFIGURATION_TYPES)
    set(default ON)
  endif()
  option(KODI_XODK_OPTIMIZED_PLAYBACK "Use the original Xbox Release video path" ${default})
  # Export CMake's resolved boolean rather than parsing the cache in the shell.
  file(GENERATE OUTPUT "${CMAKE_BINARY_DIR}/omega-http-layout"
       CONTENT "$<IF:$<BOOL:${KODI_XODK_OPTIMIZED_PLAYBACK}>,read-ahead,unbuffered>")
  if(NOT KODI_XODK_OPTIMIZED_PLAYBACK)
    return()
  endif()
  if(NOT default OR NOT KODI_XODK OR NOT KODI_XBOX_FFMPEG_PREFIX)
    message(FATAL_ERROR "Optimized playback requires single-config XODK Release with FFmpeg")
  endif()
  find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
  set(kit "${CMAKE_SOURCE_DIR}/../../xodk/player/codecs")
  set(out "${CMAKE_BINARY_DIR}/omega-codecs")
  file(GLOB_RECURSE inputs CONFIGURE_DEPENDS "${kit}/*.py" "${kit}/*.patch" "${kit}/*.h"
       "${kit}/*.cpp" "${kit}/*.json" "${kit}/*.sha256" "${KODI_XBOX_FFMPEG_PREFIX}/lib/*.a")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${inputs})
  execute_process(COMMAND "${Python3_EXECUTABLE}" -B "${kit}/build.py"
                  --prefix "${KODI_XBOX_FFMPEG_PREFIX}" --out "${out}"
                  RESULT_VARIABLE result)
  if(NOT result STREQUAL "0")
    message(FATAL_ERROR "Could not prepare the Xbox playback objects. See xbox/README.md")
  endif()
  include("${out}/objects.cmake")
  get_filename_component(prefix_real "${KODI_XBOX_FFMPEG_PREFIX}" REALPATH)
  list(LENGTH OMEGA_CODEC_OBJECTS count)
  if(NOT count EQUAL 14 OR NOT OMEGA_CODEC_BINDER OR
     NOT "${OMEGA_CODEC_PREFIX}" STREQUAL "${prefix_real}")
    message(FATAL_ERROR "Unexpected optimized playback object manifest")
  endif()
  set_source_files_properties(${OMEGA_CODEC_OBJECTS} PROPERTIES EXTERNAL_OBJECT TRUE)
  target_sources(${target} PRIVATE ${OMEGA_CODEC_OBJECTS})
  target_compile_definitions(${target} PRIVATE KODI_XODK_PLAYBACK=1)
  include(cmake/XodkTransmit.cmake)
  kodi_xodk_transmit(${target})
  include(cmake/XodkLan.cmake)
  kodi_xodk_lan(${target})
endfunction()
