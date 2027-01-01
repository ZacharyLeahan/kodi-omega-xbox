  // Destructive to playback only in this isolated test executable. Drain both
  // tracks for the same input, time video decode alone and discard all output.
  auto first = xodk::console::system::GetProcessorTimes();
  auto checkpoint = began;
  while (!p.m_bStop && !p.m_failed)
  {
    const int rc = m_stream ? m_stream->Read(m_packet) : av_read_frame(m_format, m_packet);
    if (rc < 0 && rc != AVERROR_EOF) return false;
    if (rc < 0 || m_packet->stream_index == m_videoIndex)
    {
      auto t0 = Clock::now();
      if (avcodec_send_packet(m_video,rc<0 ? nullptr : m_packet)<0) return false;
      int result = 0;
      while ((result=avcodec_receive_frame(m_video,m_frame))>=0)
      {
        ++p.m_decodedFrames;
        av_frame_unref(m_frame);
      }
      if (result!=AVERROR(EAGAIN) && result!=AVERROR_EOF) return false;
      videoTime += Clock::now()-t0;
    }
    av_packet_unref(m_packet);
    const auto t = Clock::now();
    if (t-checkpoint>std::chrono::seconds(5) || rc<0)
    {
      const auto end = xodk::console::system::GetProcessorTimes();
      if(auto* f=std::fopen("Q:\\yt-res.log","a"))
      {
        std::fprintf(f,"%ux%u wall=%lld decoded=%u vend=%lld ticks=%u idle=%u done=%u\n",
            unsigned(p.m_width),unsigned(p.m_height),
            static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(t-began).count()),
            unsigned(p.m_decodedFrames),
            static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(videoTime).count()),
            unsigned(end.elapsedMilliseconds-first.elapsedMilliseconds),unsigned(end.idleMilliseconds-first.idleMilliseconds),unsigned(rc<0));
        std::fclose(f);
      }
      checkpoint=t;
    }
    if(rc<0) return true;
  }
  return true;
