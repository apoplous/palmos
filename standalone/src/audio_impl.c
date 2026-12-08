/* miniaudio implementation unit (public domain / MIT-0, https://github.com/mackron/miniaudio)
   Only the low-level device API is needed: playback of a stereo float stream. */
#define MINIAUDIO_IMPLEMENTATION
#define MA_NO_DECODING
#define MA_NO_ENCODING
#define MA_NO_GENERATION
#define MA_NO_RESOURCE_MANAGER
#define MA_NO_NODE_GRAPH
#define MA_NO_ENGINE
#include "miniaudio.h"
