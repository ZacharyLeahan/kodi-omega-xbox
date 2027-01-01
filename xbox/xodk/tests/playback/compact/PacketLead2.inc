// SPDX-License-Identifier: GPL-2.0-or-later
// Retain demuxed video references so AAC can lead the presentation clock without
// expanding the resident set by one decoded YUV picture per frame of audio.
namespace
{
class PacketLead
{
public:
  PacketLead() = default;
  PacketLead(const PacketLead&) = delete;
  PacketLead& operator=(const PacketLead&) = delete;
  ~PacketLead()
  {
    for (auto*& packet : packets)
      av_packet_free(&packet);
  }

  bool Start()
  {
    for (auto*& packet : packets)
      if (!(packet = av_packet_alloc()))
        return false;
    active = true;
    return true;
  }

  void Clear()
  {
    if (!active)
      return;
    for (auto* packet : packets)
      av_packet_unref(packet);
    first = count = bytes = 0;
    atEnd = false;
  }

  bool Full() const { return count == Capacity || bytes >= 384 * 1024; }
  bool Empty() const { return count == 0; }
  bool Blocked() const { return atEnd || Full(); }

  // Bound the queue by packet count and stop reading after crossing the byte
  // threshold. One packet may exceed it. No packet payload is copied.
  bool Push(AVPacket* p)
  {
    if (!active || Blocked() || p->size < 0)
      return false;
    bytes += static_cast<unsigned>(p->size);
    av_packet_move_ref(packets[(first + count++) % Capacity], p);
    peakPackets = std::max(count, peakPackets);
    peakBytes = std::max(bytes, peakBytes);
    return true;
  }

  void Pop(AVPacket* p)
  {
    av_packet_move_ref(p, packets[first]);
    bytes -= static_cast<unsigned>(p->size);
    first = (first + 1) % Capacity;
    --count;
  }

  enum Step { Demux, Decode, Drain, Wait };
  Step Next(unsigned heldPictures, unsigned queuedAudio, unsigned highWater) const
  {
    if (heldPictures && queuedAudio < highWater / 2 && !Blocked())
      return Demux;
    if (heldPictures < 2 && !Empty())
      return Decode;
    if (atEnd && Empty() && !heldPictures)
      return Drain;
    if (!Blocked() && queuedAudio <= highWater)
      return Demux;
    return Wait;
  }

  bool active{}, atEnd{};
  unsigned peakPackets{}, peakBytes{};

private:
  static constexpr unsigned Capacity = 16;
  AVPacket* packets[Capacity]{};
  unsigned first{}, count{}, bytes{};
};
}
