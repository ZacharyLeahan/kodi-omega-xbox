// SPDX-License-Identifier: GPL-2.0-or-later
// Probe the H.264 4:2:0 chroma interpolation primitive offscreen on XODK.
// Each of 64 8x8 tiles uses one of the 8x8 possible fractional offsets.
#include "xbox_h264_mmx.h"

static void ProbeChroma(const uint8_t* u, int pitch)
{
  static uint8_t source[80 * 80], result[64 * 64 * 4];
  GLint vp[4], fb, mode, active, bound, env, pack, unpack;
  glGetIntegerv(GL_VIEWPORT, vp);
  glGetIntegerv(GL_FRAMEBUFFER_BINDING_EXT, &fb);
  glGetIntegerv(GL_MATRIX_MODE, &mode);
  glGetIntegerv(GL_ACTIVE_TEXTURE, &active);
  glActiveTexture(GL_TEXTURE0);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &bound);
  glGetTexEnviv(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, &env);
  glGetIntegerv(GL_PACK_ROW_LENGTH, &pack);
  glGetIntegerv(GL_UNPACK_ROW_LENGTH, &unpack);
  glPixelStorei(GL_PACK_ROW_LENGTH, 0);
  glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
  GLenum caps[] = {GL_BLEND,      GL_DEPTH_TEST, GL_CULL_FACE, GL_SCISSOR_TEST,
                   GL_ALPHA_TEST, GL_DITHER,     GL_TEXTURE_2D};
  bool enabled[7];
  for (int i = 0; i < 7; i++)
  {
    enabled[i] = glIsEnabled(caps[i]);
    glDisable(caps[i]);
  }
  glEnable(GL_TEXTURE_2D);
  glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_REPLACE);
  GLuint tex[2], fbo;
  glGenTextures(2, tex);
  for (auto t : tex)
  {
    glBindTexture(GL_TEXTURE_2D, t);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  }
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 64, 64, 0, GL_BGRA, GL_UNSIGNED_BYTE, nullptr);
  glGenFramebuffersEXT(1, &fbo);
  glBindFramebufferEXT(GL_FRAMEBUFFER_EXT, fbo);
  glFramebufferTexture2DEXT(GL_FRAMEBUFFER_EXT, GL_COLOR_ATTACHMENT0_EXT, GL_TEXTURE_2D, tex[1], 0);
  const bool valid = glCheckFramebufferStatusEXT(GL_FRAMEBUFFER_EXT) == GL_FRAMEBUFFER_COMPLETE_EXT;
  glViewport(0, 0, 64, 64);
  glMatrixMode(GL_TEXTURE);
  glPushMatrix();
  glLoadIdentity();
  glMatrixMode(GL_PROJECTION);
  glPushMatrix();
  glLoadIdentity();
  glOrtho(0, 64, 0, 64, -1, 1);
  glMatrixMode(GL_MODELVIEW);
  glPushMatrix();
  glLoadIdentity();
  glBindTexture(GL_TEXTURE_2D, tex[0]);
  auto draw = []()
  {
    glBegin(GL_QUADS);
    for (int j = 0; j < 8; j++)
      for (int i = 0; i < 8; i++)
      {
        for (int k = 0; k < 4; k++)
        {
          int x = i * 8 + (k == 1 || k == 2 ? 8 : 0), y = j * 8 + (k >= 2 ? 8 : 0);
          glTexCoord2f((x + 4 + i * 0.125f) / 80, (y + 4 + j * 0.125f) / 80);
          glVertex2f(x, y);
        }
      }
    glEnd();
  };
  auto run = [&]()
  {
    draw();
    glReadPixels(0, 0, 64, 64, GL_BGRA, GL_UNSIGNED_BYTE, result);
  };
  for (int test = 0; test < 3 && valid; test++)
  {
    unsigned seed = 7;
    for (int y = 0; y < 80; y++)
      for (int x = 0; x < 80; x++)
      {
        seed = 1664525u * seed + 1013904223u;
        source[y * 80 + x] = test == 0   ? u[(y + 140) * pitch + 280 + x]
                             : test == 1 ? seed >> 24
                                         : ((x + y) & 1) * 255;
      }
    glTexImage2D(GL_TEXTURE_2D, 0, GL_LUMINANCE8, 80, 80, 0, GL_LUMINANCE, GL_UNSIGNED_BYTE,
                 source);
    run();
    auto start = std::chrono::steady_clock::now();
    for (int n = 0; n < 32; n++)
      run();
    auto us = std::chrono::duration_cast<std::chrono::microseconds>(
                  std::chrono::steady_clock::now() - start)
                  .count();
    unsigned wrong = 0, integer = 0, maxErr = 0, hi = 0;
    uint64_t mask = 0;
    for (int y = 0; y < 64; y++)
      for (int x = 0; x < 64; x++)
      {
        int i = x / 8, j = y / 8;
        auto p = source + (y + 4) * 80 + x + 4;
        int v = ((8 - i) * (8 - j) * p[0] + i * (8 - j) * p[1] + (8 - i) * j * p[80] +
                 i * j * p[81] + 32) >>
                6;
        int got = result[4 * (y * 64 + x)];
        if (v == got)
          continue;
        mask |= uint64_t(1) << (j * 8 + i);
        ++wrong;
        integer += (!i && !j);
        hi += got > v;
        maxErr = std::max(maxErr, unsigned(std::abs(got - v)));
      }
    auto err = glGetError();
    if (auto f = std::fopen("Q:\\yt-stream.log", "a"))
    {
      std::fprintf(
          f, "chroma test=%d wrong=%u int=%u high=%u max=%u phases=%08x%08x us32=%lld err=%u\n",
          test, wrong, integer, hi, maxErr, unsigned(mask >> 32), unsigned(mask),
          static_cast<long long>(us), unsigned(err));
      std::fclose(f);
    }
  }
  if (valid)
  {
    // 7200 8x8 predictions = two 640x360 planes. Repeat a hot reference and vary the phase.
    auto* pixels = new uint8_t[640 * 720 * 4];
    auto* cpu = new uint8_t[80 * 80];
    glBindTexture(GL_TEXTURE_2D, tex[1]);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 640, 720, 0, GL_BGRA, GL_UNSIGNED_BYTE, nullptr);
    glBindTexture(GL_TEXTURE_2D, tex[0]);
    glViewport(0, 0, 640, 720);
    glMatrixMode(GL_PROJECTION);
    glLoadIdentity();
    glOrtho(0, 640, 0, 720, -1, 1);
    glMatrixMode(GL_MODELVIEW);
    if (glCheckFramebufferStatusEXT(GL_FRAMEBUFFER_EXT) == GL_FRAMEBUFFER_COMPLETE_EXT)
    {
      auto now = []() { return std::chrono::steady_clock::now(); };
      auto micros = [](auto a, auto b)
      {
        return static_cast<long long>(
            std::chrono::duration_cast<std::chrono::microseconds>(b - a).count());
      };
      for (int trial = 0; trial < 4; trial++)
      {
        glFinish();
        auto begin = now();
        for (int j = 0; j < 90; j++)
        {
          glBegin(GL_QUADS);
          for (int i = 0; i < 80; i++)
          {
            for (int k = 0; k < 4; k++)
            {
              int x = i * 8 + (k == 1 || k == 2 ? 8 : 0), y = j * 8 + (k >= 2 ? 8 : 0);
              glTexCoord2f((x - i / 8 * 64 + 4 + (i % 8) * 0.125f) / 80,
                           (y - j / 8 * 64 + 4 + (j % 8) * 0.125f) / 80);
              glVertex2f(x, y);
            }
          }
          glEnd();
        }
        glFinish();
        auto gpu = now();
        glReadPixels(0, 0, 640, 720, GL_BGRA, GL_UNSIGNED_BYTE, pixels);
        auto back = now();
        unsigned mismatch = 0;
        for (int j = 0; j < 90; j++)
          for (int i = 0; i < 80; i++)
          {
            const int pos = j % 8 * 8 * 80 + i % 8 * 8;
            xbox_chroma(cpu + pos, source + pos + 4 * 80 + 4, 80, 8, i % 8, j % 8);
          }
        auto end = now();
        for (int y = 0; y < 720; y++)
          for (int x = 0; x < 640; x++)
            mismatch += pixels[(y * 640 + x) * 4] != cpu[y % 64 * 80 + x % 64];
        auto err = glGetError();
        if (auto f = std::fopen("Q:\\yt-stream.log", "a"))
        {
          std::fprintf(
              f, "batch trial=%d submitFinish=%lld read=%lld mmx=%lld mismatch=%u err=%u\n", trial,
              micros(begin, gpu), micros(gpu, back), micros(back, end), mismatch, unsigned(err));
          std::fclose(f);
        }
      }
    }
    delete[] cpu;
    delete[] pixels;
  }

  glPopMatrix();
  glMatrixMode(GL_PROJECTION);
  glPopMatrix();
  glMatrixMode(GL_TEXTURE);
  glPopMatrix();
  glMatrixMode(mode);
  glBindFramebufferEXT(GL_FRAMEBUFFER_EXT, fb);
  glDeleteFramebuffersEXT(1, &fbo);
  glDeleteTextures(2, tex);
  glViewport(vp[0], vp[1], vp[2], vp[3]);
  glBindTexture(GL_TEXTURE_2D, bound);
  glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, env);
  for (int i = 0; i < 7; i++)
  {
    if (enabled[i])
      glEnable(caps[i]);
    else
      glDisable(caps[i]);
  }
  glPixelStorei(GL_PACK_ROW_LENGTH, pack);
  glPixelStorei(GL_UNPACK_ROW_LENGTH, unpack);
  glActiveTexture(active);
}
