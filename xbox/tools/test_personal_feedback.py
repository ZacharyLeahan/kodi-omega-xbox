#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the shipped input decisions and FTP labels with a host clock and fake pads."""
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

XBOX = Path(__file__).resolve().parents[1]
PADS = XBOX / "port/xbmc/peripherals"


def section(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first)]


def check_navigation():
    skin = XBOX / "port/addons/skin.estuary/xml"
    keys = ET.parse(XBOX / "port/system/keymaps/xbox-controls.xml")
    assert keys.findtext("global/gamepad/leftthumbbutton") == "noop"
    views = ET.parse(skin / "XboxMediaViews.xml")
    tabs = views.findall("./include[@name='XboxOptionsTab']")
    assert len(tabs) == 1
    for window, name in (("Programs", "MyPrograms"), ("Music", "MyMusicNav"), ("Videos", "MyVideoNav"),
                         ("window1111", "Custom_1111_AllVideos")):
        assert keys.findtext(window + "/gamepad/leftthumbbutton") == "Menu"
        xml = ET.parse(skin / (name + ".xml"))
        assert xml.findtext("menucontrol") == "9000"
        assert len(xml.findall(".//include[.='XboxOptionsTab']")) == 1
        assert xml.find(".//control[@id='9000']") is not None
    shared = views.find("./include[@name='XboxMediaViews']/definition")
    for view, direction in (("wall", "onleft"), ("strip", "onup"), ("list", "onleft")):
        control = shared.find(".//control[@id='$PARAM[" + view + "_id]']")
        assert control.findtext(direction) == "9000"
    mixed = ET.parse(skin / "Custom_1111_AllVideos.xml")
    panel = mixed.find(".//control[@id='510']")
    assert panel.findtext("onleft") == panel.findtext("onup") == "9000"
    assert mixed.find(".//control[@id='9000']/onright").text == "510"
    print("PASS scoped LS, Options targets and directional routes")


def main():
    check_navigation()
    home = ET.parse(XBOX / "port/addons/skin.estuary/xml/Home.xml")
    labels = [i.text for i in home.iter("label")]
    assert "$INFO[Window(Home).Property(FtpActivity)]" in labels
    assert "Video details unavailable" in labels
    skin = XBOX / "port/addons/skin.estuary/xml/Includes.xml"
    flags = ET.parse(skin).find(".//include[@name='MediaFlags']/definition/control")
    row = ET.tostring(flags, encoding="unicode")
    size = "$INFO[$PARAM[infolabel_prefix]ListItem.Property(Xbox.WatchSize)]"
    assert row.index("ListItem.Duration") < row.index(size) < row.index("ListItem.VideoCodec")
    assert "addons/skin.estuary/xml/Includes.xml" not in (XBOX / "shared-files.txt").read_text().splitlines()
    provider = (XBOX / "port/xbmc/guilib/listproviders/DirectoryProvider.cpp").read_text(encoding="utf8")
    pads = (PADS / "Peripherals.cpp").read_text(encoding="utf8")
    axis = (PADS / "SDLJoystick.cpp").read_text(encoding="utf8")
    watch = (XBOX / "port/xbmc/video/VideoThumbLoader.cpp").read_text(encoding="utf8")
    source = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <mutex>
#include <vector>
#include <unordered_map>
#include <string>
""" + section(provider, "class WatchSizes", "WatchSizes watchSizes;") + r"""
#include "ftp_server.hpp"
#define MKTAG(a,b,c,d) ((a) | ((b)<<8) | ((c)<<16) | (uint32_t(d)<<24))
""" + section(watch, "constexpr bool IsXvidTag", "bool FillWatchDetails") + """
static_assert(IsXvidTag(MKTAG('x','v','i','d')));
static_assert(IsXvidTag(MKTAG('X','V','I','D')));
static_assert(IsXvidTag(MKTAG('X','v','i','D')));
static_assert(!IsXvidTag(MKTAG('D','I','V','X')));
static_assert(!IsXvidTag(MKTAG('m','p','4','v')));
#define XODK 1
#define MAX_AXISAMOUNT 32768
enum { WINDOW_HOME=10, KEY_BUTTON_DPAD_LEFT, KEY_BUTTON_DPAD_RIGHT,
       KEY_BUTTON_DPAD_UP, KEY_BUTTON_DPAD_DOWN, KEY_BUTTON_Y };
uint32_t now;
uint64_t SDL_GetTicks() { return now; }
namespace CTimeUtils { uint32_t GetFrameTime() { return now; } }
struct CJoystick {
  struct Axis { int val, rest; bool trigger; };
  std::vector<Axis> m_Axes;
  int m_AxisIdx = -1, m_DeadzoneRange = 6553;
  int GetAxisWithMaxAmount() const;
  bool active = false;
  bool HasActiveInput() const { return active; }
};
""" + section(axis, "int CJoystick::GetAxisWithMaxAmount", "float CJoystick::GetAmount") + """
struct Sampler {
  uint32_t held{}, m_pressed{}, m_pending{};
  uint64_t m_time{};
  int m_window{};
  bool m_seen{};
  uint32_t Read() { return held; }
""" + section(pads, "  void Begin(int window)", "  std::mutex mutex;") + section(
        pads, "  void Observe(uint32_t code", "  int m_window") + """
  std::mutex m_injectMutex;
  CJoystick m_joystick;
  uint32_t m_injectedButton{}, m_injectedUntil{};
  bool m_injectedHeld{};
  uint32_t poll(uint32_t buttonCode=0) {
""" + section(pads, "  {\n    std::lock_guard lock(m_injectMutex);", "  // The left stick") + """
    return buttonCode;
  }
};
int main() {
  WatchSizes sizes;
  int calls = 0;
  auto lookup = [&]() { ++calls; return 3500000000LL; };
  assert(sizes.Get("first", 607868280, lookup) == 607868280);
  assert(sizes.Get("first", 0, lookup) == 607868280 && calls == 0);
  for (int i = 0; i < 100; ++i)
    assert(sizes.Get("second", 0, lookup) == 3500000000LL);
  assert(calls == 1);
  assert(sizes.Get("second", 123, lookup) == 123);
  assert(sizes.Get("second", 0, lookup) == 123 && calls == 1);
  sizes.Clear();
  assert(sizes.Get("second", 0, lookup) == 3500000000LL && calls == 2);
  assert(sizes.Get("late", 0, [] { return 0; }) == 0);
  assert(sizes.Get("late", 0, lookup) == 3500000000LL && calls == 3);
  sizes.Get("race", 0, [&] { sizes.Clear(); return 9; });
  assert(sizes.Get("race", 0, lookup) == 3500000000LL && calls == 4);
  using kodi::ftp::HomeLabel;
  assert(HomeLabel({true,0,0,0}).empty());
  assert(HomeLabel({true,2,0,0}) == "FTP 2");
  assert(HomeLabel({true,2,1,1}) == "FTP 2 ↑ ↓");
  assert(HomeLabel({true,1,0,1}) == "FTP 1 ↓");
  CJoystick pad;
  pad.m_Axes = {{7500,0,false},{-32000,-32768,true}};
  assert(pad.GetAxisWithMaxAmount() == -1);
  pad.m_AxisIdx = 0;
  assert(pad.GetAxisWithMaxAmount() == 0);
  pad.m_Axes[0].val = 0;
  assert(pad.GetAxisWithMaxAmount() == -1);
  pad.m_Axes[1].val = 0;
  assert(pad.GetAxisWithMaxAmount() == 1);
  Sampler s;
  s.Begin(WINDOW_HOME);
  s.Observe(KEY_BUTTON_DPAD_LEFT,false);
  s.Observe(0,false);
  assert(s.Finish(0) == KEY_BUTTON_DPAD_LEFT);
  assert(!s.Finish(0));
  s.Observe(KEY_BUTTON_DPAD_UP,false);
  s.held = KEY_BUTTON_DPAD_DOWN;
  assert(!s.Finish(0));
  s.held = 0;
  assert(!s.Finish(0));
  s.Observe(KEY_BUTTON_DPAD_LEFT,false);
  s.Observe(0,false);
  s.Begin(20);
  assert(!s.Finish(0));
  s.m_injectedUntil=100;
  s.m_injectedButton=1;
  assert(s.poll(2)==2 && !s.poll());
  s.m_injectedButton=1;
  s.m_joystick.active=true;
  assert(!s.poll());
  s.m_joystick.active=false;
  assert(!s.poll());
  s.m_injectedButton=1;
  now=100;
  assert(!s.poll());
  now=UINT32_MAX-20;
  s.m_injectedButton=1;
  assert(s.poll()==1 && !s.poll());
}
"""
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp) / "feedback.exe"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-x", "c++",
                        "-I", XBOX / "xodk/application/ftp", "-", "-o", exe],
                       input=source.encode(), check=True)
        subprocess.run([exe], check=True)
    print("PASS size cache, badge order, AVI tags, Home XML, FTP counts, axis noise, tap handoff and remote input expiry")


if __name__ == "__main__":
    main()
