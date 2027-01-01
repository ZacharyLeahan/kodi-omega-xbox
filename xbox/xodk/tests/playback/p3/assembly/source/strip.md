## Optional H.264 horizontal intermediate cache

Complete the [fractional-pixel fusion trial](../../../../../player/pentium3-trial/fusion.md), then place `strip.py`, `strip.cmake`, `strip_validate.c` and `rolling.py` in that same scratch directory.

```powershell
python -B strip.py
if ($LASTEXITCODE) { throw 'Horizontal intermediate checks failed' }
```

Use `strip.cmake` in place of `fusion.cmake`. The only changed link input is `strip.o` in place of `fusion.o`. The generator exports `patch(text)` for combined experiments. Validate each combination separately.

### What is shared

This targets 8-bit luma phases **2,1** and **2,3** (dispatch indices 6 and 14), put and average, widths 8 and 16. The 1,2 and 3,2 phases already share an unrounded vertical prediction in the fusion trial. In the opposite direction the previous code computed a complete two-pass diagonal prediction and an additional horizontal prediction of the same block. The new order applies the separable filter horizontally first, saving each signed intermediate once. The next pass computes the diagonal six-tap sum and normalizes the required center row from those same intermediates. It clips each predictor before the rounded average. An average-mode call performs its final destination blend last.

An N by N block caches N by (N + 5) signed 16-bit values on the stack, using 672 bytes at width 16 and 208 at width 8. No entries survive the function call and no memory is shared between blocks. Reuse is guaranteed for each eligible prediction, including temporary emulated edges, with no lifetime tracking. It reads only the six-tap footprint. Input and output pitches may be negative.

### Arithmetic

For source bytes A through F the stored value is `A + F - 5*(B+E) + 20*(C+D) + 16`. There is no shift or clipping in that pass. The fixed bias provides the horizontal rounding term when shifted by five. The second filter's coefficients sum to 32 and carry this bias to the diagonal rounding term of 512.

The biased words lie in [?2,534, 10,726]. For their vertical pairs T = A + F, U = B + E and V = C + D, the second pass forms Q = floor((T ? U)/4) ? U. Q is in [?28,082, 11,698]. The next operation uses saturated addition Q + V. Positive saturation requires V ? 21,070 and already yields 255 after final clipping. Negative saturation requires V ? ?4,687 and already yields zero. The other operations stay in range. The two arithmetic shifts and final add preserve the exact floor of the full six-tap normalization.

### Verification

The verifier repeats 200,704 FFmpeg comparisons and performs 4,096 independent 32-bit oracle checks for the two changed phases. Guard pages alternate between left and right boundaries of each legal input row. Tests cover positive and negative strides, put and average, random bytes, extreme values, both signed saturation directions, output guards and x87 state. Windows page APIs are linked only to the host checker.

The tested code section was 29,867 bytes, 1,056 bytes above the starting dispatch object. Its SHA-256 was `88c6c1aab4de95be9cc6e6f68d69fb44f832420e2f5914adcd2aefad64235afc`. Expanding the actual i686 instructions for the 16-wide phase 6 put call gave 3,872 instructions in the original path and 2,793 after the change. Packed multiplies fell from 160 to 84. Only two phase indices can benefit, so use matched physical Xbox measurements to quantify the complete decoder effect.

The six-tap and signed-word normalization adapt [FFmpeg n4.4 MMXEXT interpolation](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/h264_qpel_8bit.asm), copyright 2004-2005 Michael Niedermayer and Loren Merritt and 2012 Daniel Kang, under LGPL-2.1-or-later. Preserve original notices and matching source for modified objects.
