# Bloodbird Roadmap (1:1 Ladybird -> Blood Port)

> Upstream reference: `LadybirdBrowser/ladybird` @ `f21f436b6a953110deb17e322426bbfcdf0adbcb` (shallow clone in `upstream/ladybird/`, gitignored).
> Compiler: `blood 0.0.21` (`#ecd70744`).

## Upstream Inventory Summary

| Section | Directories | Files | Source LOC |
| --- | ---: | ---: | ---: |
| `Libraries/` | 47 | 6,324 | 2,263,356 |
| `Services/` | 15 | 568 | 187,034 |
| `UI/` | 3 | 252 | 84,922 |
| **Total** | **65** | **7,144** | **2,535,312** |

## Phase Overview

| Phase | Scope | Status | Gate |
| --- | --- | --- | --- |
| **Phase 1** | Core vertical slice: `liburl`, `libhttp`, `libhtml`, `libcss`, `libjs`, `libgfx`, `libweb`, `apps/bloodbird` (headless + `pkg/ui` Wayland GUI on `DP-3`) | **Done** | 72/72 unit tests, 16/16 LibJS + 3/3 LibWeb + 25/25 upstream HTML DOM lockstep, live HTTPS (`https://example.com`), headless PNG + live `DP-3` screenshot |
| **Phase 2** | Full `LibURL` (IPv4/IPv6/RFC 5952, IDNA punycode, PSL, `file://`, `URLSearchParams`, `URLPattern`), HTML5 adoption agency/foster parenting/SVG+MathML foreign content/`<template>`/`query_selector`, `LibTextCodec`, `LibUnicode`, `LibXML` | **Done** | `liburl` 35/35, `libhtml` 28/28, `libtextcodec` 5/5, `libunicode` 5/5, `libxml` 3/3, HTML5/SVG 8/8, upstream HTML55 55/55 |
| **Phase 3** | Full `LibWeb/CSS` (Grid, `calc()`/`min()`/`max()`/`clamp()`, `::before`/`::after`, `@layer`, `@supports`, `@font-face`, `@keyframes`/transitions, `:nth-child`/`[attr=val i]`, `float`/`clear`, `transform`, `box-shadow`, `linear-gradient`, `z-index`, `position`, `box-sizing`) + `LibWeb/Layout` (Grid, floats, tables/`colspan`, positioned, `overflow: hidden` clipping, stacking contexts) | **Done** | `libcss` 15/15, `libweb` 14/14, Phase 3 CSS/Layout 6/6, Phase 3B Wave 2 8/8, pixel & headless PNG verified |
| **Phase 4** | Tracing `LibGC` heap + Full `LibJS` (prototypes, ES6 classes/`extends`/`super`, Promises/microtasks, `async`/`await`, RegExp, bytecode compiler + stack VM, generators/iterators, ES modules, `ArrayBuffer`/TypedArrays/`DataView`, `Proxy`/`Reflect`, `BigInt`, `Intl`, `Map`/`Set`/`Error`/`Symbol`) | **Done** | `libgc` 6/6, `libjs` 37/37, Phase 4 18/18, Phase 4B 14/14, upstream Ladybird `js` diff 42/46 exact (+4 matching resolved Promise values) |
| **Phase 5** | Full `LibGfx` + `LibCompositing` (HarfBuzz/FreeType glyph shaping, Skia-equivalent path/gradient/filter/blend ops, display-list tiled GPU compositing on `wgpu-native`) | Planned | `Tests/LibGfx` + `Tests/LibWeb/Screenshot` pixel diffs |
| **Phase 6** | Full `LibHTTP`, `LibFetch`, `LibWebSocket`, `LibDNS`, `LibDatabase` (`pkg/bsqlite` IndexedDB/cookies/history/storage), `LibCrypto` (WebCrypto) | Planned | `Tests/LibHTTP` + `Tests/LibWeb` Fetch/Storage WPT |
| **Phase 7** | `LibWasm` (binary decoder, validator, interpreter, WASI/JS bindings) + `LibDevTools` (inspector/console/network) | Planned | WebAssembly spec core tests |
| **Phase 8** | `LibJS` & `LibWasm` JIT compilers (x86-64 / AArch64 baseline + optimizing tiers) | Planned | Benchmarks + `test262` / Wasm spec |
| **Phase 9** | Multi-process architecture (`LibIPC`, `Hub`, `WebContent`, `RequestServer`, `ImageDecoder`, `Compositor`, `LibSandbox`, `WebDriver`) | Planned | WPT WebDriver harness + sandbox tests |
| **Phase 10** | Media stack (`LibAudio`, `LibMedia`, `LibMediaCodecs`, `VideoDecoderServer`, `LibWebRTC`, `CameraServer`, `ScreenCaptureServer`) + full Qt/desktop parity in `pkg/ui` | Planned | Audio/video/WebRTC conformance |

## Complete `Libraries/` Mapping (47 Upstream Directories)

| Upstream Library | Files | LOC | Bytes | Phase | Blood Target | Test Gate |
| --- | ---: | ---: | ---: | --- | --- | --- |
| `Libraries/LibWeb` | 2,877 | 1,159,435 | 49,848,265 | Phase 1 (Core) -> Phase 2-3 (Full HTML/CSS/Layout/DOM) | pkg/libhtml, pkg/libcss, pkg/libweb | `Tests/LibWeb (WPT)` |
| `Libraries/LibJS` | 729 | 420,692 | 16,695,313 | Phase 1 (Core) -> Phase 4 (Full+Bytecode) -> Phase 8 (JIT) | pkg/libjs | `Tests/LibJS (52k+ test262)` |
| `Libraries/LibWebView` | 461 | 178,140 | 7,847,839 | Phase 9-10 | pkg/libwebview | `Tests/LibWebView` |
| `Libraries/LibMedia` | 207 | 60,549 | 2,242,521 | Phase 10 | pkg/libmedia | `Tests/LibMedia` |
| `Libraries/LibCompositing` | 130 | 57,878 | 2,388,471 | Phase 9 | pkg/libcompositing + wgpu/Vulkan | `Tests/LibCompositing` |
| `Libraries/LibWasm` | 110 | 40,375 | 1,647,825 | Phase 7 | pkg/libwasm (interpreter -> JIT) | `Tests/LibWasm (spec suite)` |
| `Libraries/LibGfx` | 184 | 39,464 | 1,450,528 | Phase 1 (Core) -> Phase 5 (Skia/Path/Text) | pkg/libgfx + Blood pkg/image, pkg/svg | `Tests/LibGfx` |
| `Libraries/LibWebCommon` | 342 | 38,822 | 1,424,734 | Phase 9-10 | pkg/libwebcommon | `Tests/LibWebCommon` |
| `Libraries/LibMediaCodecs` | 153 | 26,590 | 1,044,683 | Phase 10 | pkg/libmediacodecs / FFmpeg FFI | `Tests/LibMedia` |
| `Libraries/LibFetch` | 136 | 23,157 | 990,839 | Phase 3 | pkg/libhttp + Fetch API | `Tests/LibWeb/Fetch` |
| `Libraries/LibCore` | 161 | 22,519 | 744,735 | Phase 9-10 | pkg/libcore | `Tests/LibCore` |
| `Libraries/LibIPC` | 89 | 22,473 | 823,259 | Phase 9 | pkg/libipc (multi-process framing) | `Tests/LibIPC` |
| `Libraries/LibGC` | 83 | 20,228 | 786,847 | Phase 4 | pkg/libgc (tracing GC for JS/DOM) | `Tests/LibGC` |
| `Libraries/LibHTTP` | 57 | 15,657 | 576,089 | Phase 1 (Core) | pkg/libhttp + Blood pkg/http | `Tests/LibHTTP` |
| `Libraries/LibDNS` | 24 | 13,952 | 530,490 | Phase 6 | std.net / pkg/libdns | `Tests/LibDNS` |
| `Libraries/LibUnicode` | 66 | 12,608 | 434,328 | Phase 2 | std.unicode + HarfBuzz | `Tests/LibUnicode` |
| `Libraries/LibURL` | 48 | 12,427 | 482,684 | Phase 1 (Core) | pkg/liburl (partial 1:1) | `Tests/LibURL/TestURL.cpp` |
| `Libraries/LibDevTools` | 91 | 12,423 | 430,277 | Phase 7 | pkg/libdevtools (CDP/WebSocket) | `Tests/LibDevTools` |
| `Libraries/LibRegex` | 20 | 11,186 | 425,107 | Phase 2 | Blood pkg/regex | `Tests/LibRegex` |
| `Libraries/LibAudio` | 50 | 8,182 | 310,157 | Phase 10 | Blood pkg/audio + PipeWire | `Tests/LibAudio` |
| `Libraries/LibSandbox` | 21 | 8,138 | 312,583 | Phase 9 | seccomp/landlock Linux sandbox | `Tests/LibSandbox` |
| `Libraries/LibAllocator` | 28 | 7,571 | 267,848 | Phase 9-10 | pkg/liballocator | `Tests/LibAllocator` |
| `Libraries/LibXML` | 26 | 6,861 | 253,925 | Phase 2 | Blood pkg/xml | `Tests/LibXML` |
| `Libraries/LibMediaClient` | 29 | 6,520 | 239,486 | Phase 9-10 | pkg/libmediaclient | `Tests/LibMediaClient` |
| `Libraries/LibWebRTC` | 11 | 5,943 | 233,397 | Phase 10 | pkg/libwebrtc (deferred) | `Tests/LibWebRTC` |
| `Libraries/LibCrypto` | 17 | 5,892 | 218,538 | Phase 6 | Blood pkg/tls + std.crypto | `Tests/LibCrypto` |
| `Libraries/LibTest` | 26 | 5,608 | 192,312 | Phase 9-10 | pkg/libtest | `Tests/LibTest` |
| `Libraries/LibWebSocket` | 15 | 2,923 | 115,725 | Phase 6 | Blood pkg/http (WebSocket) | `Tests/LibWebSocket` |
| `Libraries/LibRequests` | 23 | 2,530 | 102,386 | Phase 9-10 | pkg/librequests | `Tests/LibRequests` |
| `Libraries/RustObjectiveC` | 9 | 2,461 | 94,224 | Phase 9-10 | pkg/rustobjectivec | `Tests/RustObjectiveC` |
| `Libraries/LibImageDecoders` | 7 | 2,142 | 76,880 | Phase 1 (Delegated) | Blood pkg/image (PNG/JPEG/GIF/BMP/WebP) | `Tests/LibGfx` |
| `Libraries/LibScreenCapture` | 15 | 1,743 | 61,807 | Phase 9-10 | pkg/libscreencapture | `Tests/LibScreenCapture` |
| `Libraries/LibDatabase` | 4 | 1,192 | 47,103 | Phase 6 | Blood pkg/bsqlite / pkg/kv | `Tests/LibDatabase` |
| `Libraries/LibWakeLock` | 12 | 1,071 | 34,575 | Phase 9-10 | pkg/libwakelock | `Tests/LibWakeLock` |
| `Libraries/LibPlatformFeatures` | 7 | 929 | 33,873 | Phase 9-10 | pkg/libplatformfeatures | `Tests/LibPlatformFeatures` |
| `Libraries/LibTextCodec` | 8 | 919 | 32,218 | Phase 2 | std.text + UTF-8/legacy decoders | `Tests/LibTextCodec` |
| `Libraries/LibFileSystem` | 2 | 695 | 24,607 | Phase 9-10 | pkg/libfilesystem | `Tests/LibFileSystem` |
| `Libraries/LibCamera` | 11 | 636 | 18,124 | Phase 9-10 | pkg/libcamera | `Tests/LibCamera` |
| `Libraries/LibGamepad` | 2 | 576 | 21,104 | Phase 9-10 | pkg/libgamepad | `Tests/LibGamepad` |
| `Libraries/LibThreading` | 7 | 545 | 15,790 | Phase 9-10 | pkg/libthreading | `Tests/LibThreading` |
| `Libraries/LibCompress` | 4 | 492 | 17,099 | Phase 2 | std.compress + Blood pkg/brotli | `Tests/LibCompress` |
| `Libraries/LibSyntax` | 9 | 477 | 13,355 | Phase 9-10 | pkg/libsyntax | `Tests/LibSyntax` |
| `Libraries/LibDiff` | 6 | 349 | 10,391 | Phase 9-10 | pkg/libdiff | `Tests/LibDiff` |
| `Libraries/LibImageDecoderClient` | 2 | 231 | 8,565 | Phase 9-10 | pkg/libimagedecoderclient | `Tests/LibImageDecoderClient` |
| `Libraries/LibMain` | 2 | 96 | 2,501 | Phase 9-10 | pkg/libmain | `Tests/LibMain` |
| `Libraries/LibWebRTCClient` | 2 | 45 | 1,665 | Phase 9-10 | pkg/libwebrtcclient | `Tests/LibWebRTCClient` |
| `Libraries/RustAllocator` | 1 | 14 | 555 | Phase 9-10 | pkg/rustallocator | `Tests/RustAllocator` |

## Complete `Services/` Mapping (15 Upstream Directories)

| Upstream Service | Files | LOC | Bytes | Phase | Blood Target |
| --- | ---: | ---: | ---: | --- | --- |
| `Services/Compositor` | 159 | 61,538 | 2,583,515 | Phase 1 (in-proc) -> Phase 9 (multi-proc) | `apps/bloodbird` / `services/compositor` |
| `Services/MediaServer` | 117 | 45,754 | 1,807,989 | Phase 9-10 | `apps/bloodbird` / `services/mediaserver` |
| `Services/RequestServer` | 61 | 26,377 | 1,088,574 | Phase 1 (in-proc) -> Phase 9 (multi-proc) | `apps/bloodbird` / `services/requestserver` |
| `Services/WebContent` | 41 | 15,923 | 778,467 | Phase 1 (in-proc) -> Phase 9 (multi-proc) | `apps/bloodbird` / `services/webcontent` |
| `Services/ScreenCaptureServer` | 41 | 10,790 | 407,894 | Phase 9-10 | `apps/bloodbird` / `services/screencaptureserver` |
| `Services/Hub` | 26 | 6,602 | 254,398 | Phase 9-10 | `apps/bloodbird` / `services/hub` |
| `Services/AudioServer` | 35 | 6,390 | 253,613 | Phase 9-10 | `apps/bloodbird` / `services/audioserver` |
| `Services/CameraServer` | 34 | 6,136 | 223,520 | Phase 9-10 | `apps/bloodbird` / `services/cameraserver` |
| `Services/WebDriver` | 11 | 4,092 | 195,658 | Phase 9-10 | `apps/bloodbird` / `services/webdriver` |
| `Services/VideoDecoderServer` | 12 | 1,462 | 55,324 | Phase 9-10 | `apps/bloodbird` / `services/videodecoderserver` |
| `Services/ImageDecoder` | 10 | 677 | 26,050 | Phase 1 (in-proc) -> Phase 9 (multi-proc) | `apps/bloodbird` / `services/imagedecoder` |
| `Services/SystemProbe` | 11 | 445 | 19,498 | Phase 9-10 | `apps/bloodbird` / `services/systemprobe` |
| `Services/CrashSymbolizer` | 3 | 369 | 14,632 | Phase 9-10 | `apps/bloodbird` / `services/crashsymbolizer` |
| `Services/WebRTCClient` | 6 | 317 | 11,432 | Phase 9-10 | `apps/bloodbird` / `services/webrtcclient` |
| `Services/ProcessReaper` | 1 | 162 | 5,993 | Phase 9-10 | `apps/bloodbird` / `services/processreaper` |

## Complete `UI/` Mapping (3 Upstream Directories)

| Upstream UI | Files | LOC | Bytes | Phase | Blood Target |
| --- | ---: | ---: | ---: | --- | --- |
| `UI/Qt` | 252 | 84,922 | 3,385,329 | Phase 1 (`pkg/ui` chrome) -> Phase 10 | `apps/bloodbird` |
| `UI/Icons` | 0 | 0 | 0 | Phase 1 (`pkg/ui` chrome) -> Phase 10 | `apps/bloodbird` |
| `UI/cmake` | 0 | 0 | 0 | Phase 1 (`pkg/ui` chrome) -> Phase 10 | `apps/bloodbird` |

## Lockstep Workflow (Mirrors Ladybird 2026 Rust Migration)

1. Pick one cohesive module or spec section from the active phase.
2. Inspect the corresponding files in `upstream/ladybird/`.
3. Port faithfully into the matching `pkg/<lib>/` package following `AGENTS.md`.
4. Add/extend lockstep fixtures in `scripts/lockstep-diff.py` comparing against upstream `Tests/`.
5. Run `nix develop --option builders "" --command bash -lc "blood check && blood test && blood lint"`.
6. Commit atomically with `Assisted-by: <model name>` trailer.
