# Identify failures before decoder startup

This optional Xbox diagnostic keeps the direct C++ provider, HTTP request, TLS verification, response limits and format choice unchanged. It classifies preparation exceptions and then rethrows. A separate copy of the provider function is generated from the paired header in a disposable build so no other translation unit needs to change. For [the provider source](../../../application/addons/YouTubeStream.cpp) and its adjacent header, generate a new file with

~~~sh
python -B reason_player.py YouTubeStream.cpp YouTubeProbe.h WORK/Observed.cpp
~~~

Use the same compiler recipe as the [transfer experiment](README.md). Make sure assertions are enabled in the Python generator. Check that the request up to and including Post matches the header verbatim, and that the catch block does not return a stream. Verify the resulting binary and 104-byte HTTP layout before launch. The observer generated against the checked-in source was byte-identical after newline normalization to the file compiled on the host. Replacement object `5663de6e8c0f73075451624e72182785f1ed9c10a69f16a13e92ced71c6f2376`. Release diagnostic XBE `a19b0134c58e48d739b71a31d62ef2c502794c938e70cd87389afd8a23d4fc39`.

Read only new numeric failure records from the private test folder after the player returns to idle. Step 1 covers session construction, 2 obtains the player response, 3 selects and opens the media. Code 101 is the existing unavailable exception. The observer emits one additional code first when the player status or returned ID failed validation. 110 denotes a sign-in requirement, 111 unavailable playback, 112 a service error, 113–114 a content or age check, 115 an offline live source, 116 a mismatched identifier, 117 an absent status and 199 another status. Never log identifiers, service messages, body text, cookies or URLs. Honor access decisions. The test adds no sign-in mechanism and no retry policy.

## Physical results

On the regular kernel, control `f9ca3be1` could not open a 480p30 or a 720p25 selection. The first classifier `4b006bc0c8dd17a5e57db3b55cbc27e34ed7e3875b09a872489b749547a56b09` placed the 720p25 and 720p24 failures at step 2, code 101. This occurs after the player response was parsed and before a media range or decoder was opened. Count these as failed opens. They have no FPS, startup-to-first-picture or A/V result.

At 08:52 UTC the observer classified one 480p30 request as step 2, code 110, followed by the ordinary code 101. The player service required sign-in and no stream was opened. Testing stopped there. This result does not identify the specific status behind the previous two generic 101 responses. It does not establish a permanent outage or a decoder regression. No retries with a different client, alternate origin, credentials or changed authentication were attempted. The [range sizing and decoder lead experiments](README.md) remain unqualified on the live service. The [same-packet studies](../spatial/physical.md) still describe native source decoding without live delivery cost.
