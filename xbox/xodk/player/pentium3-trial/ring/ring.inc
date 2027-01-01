// SPDX-License-Identifier: GPL-2.0-or-later
// All sets belong to the render thread. Each holds one independent GPU reader.
struct XboxVideoRing
{
  struct Set
  {
    CXboxPlanarVideo texture;
    AVBufferRef* held{};
    uint32_t fence{};
  };
  static constexpr unsigned Size=3;
  Set sets[Size]{};
  unsigned current=Size-1;
  bool Allocated() const
  {
    for (const auto& view : sets)
      if (view.held || view.texture.Allocated()) return true;
    return false;
  }
  template<class Ready>
  int Pick(Ready ready) const
  {
    for (unsigned distance=1; distance<=Size; ++distance)
    {
      const unsigned i=(current+distance)%Size;
      const auto& view=sets[i];
      if (!view.held || (view.fence && ready(view.fence))) return int(i);
    }
    return -1;
  }
};
