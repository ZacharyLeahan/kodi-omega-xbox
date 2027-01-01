// SPDX-License-Identifier: GPL-2.0-or-later
// Isolated reference run only. One movie worker per title, serial opens.
extern "C" {
#include <libavutil/adler32.h>
}
namespace
{
AVAdler referenceHash = 1;
unsigned referencePictures = 0;

bool OpenReference(AVStream* stream, AVCodecID id, AVCodecContext*& context)
{
  referenceHash = 1;
  referencePictures = 0;
  static unsigned part2Opens = 0;
  // Alternate the existing Xbox IDCT selection and portable simple IDCT.
  // Retain FFmpeg's default get_buffer2 and the original picture queue in both.
  if (id != AV_CODEC_ID_MPEG4 || (++part2Opens & 1))
    return XboxFFmpeg::OpenDecoder(stream, id, context);
  const AVCodec* codec = avcodec_find_decoder(id);
  if (!codec || stream->codecpar->codec_id != id)
    return false;
  context = avcodec_alloc_context3(codec);
  if (!context || avcodec_parameters_to_context(context, stream->codecpar) < 0)
    return false;
  context->idct_algo = FF_IDCT_SIMPLE;
  return avcodec_open2(context, codec, nullptr) == 0;
}

void ReferencePicture(const AVFrame* frame)
{
  for (unsigned plane = 0; plane != 3; ++plane)
  {
    const int w = plane ? (frame->width + 1) / 2 : frame->width;
    const int h = plane ? (frame->height + 1) / 2 : frame->height;
    for (int y = 0; y < h; ++y)
      referenceHash = av_adler32_update(referenceHash,
          frame->data[plane] + y * frame->linesize[plane], w);
  }
  ++referencePictures;
}
}
