if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  function(add_legacy_kernels)
    set(d "${CMAKE_CURRENT_FUNCTION_LIST_DIR}")
    target_sources(xbmc PRIVATE
      "${d}/entropy-out/fastcache.o" "${d}/cache.o" "${d}/eighth.o" "${d}/fpel.o" "${d}/h264_qpel_8bit.o" "${d}/h264_chromamc.o"
      "${d}/weighted/h264dsp.o" "${d}/dsp.o" "${d}/h264_idct.o" "${d}/h264_deblock.o")
  endfunction()
  cmake_language(DEFER CALL add_legacy_kernels)
endif()
