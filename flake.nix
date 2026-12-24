{
  description = "Bloodbird — 1:1 Ladybird browser port in Blood";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs { inherit system; };

        bloodbirdCLibs = with pkgs; [
          wayland
          libxkbcommon
          libxcb
          libxcb.dev
          wgpu-native
          vulkan-loader
          mesa
          libglvnd
          harfbuzz
          fontconfig
          freetype
          dbus
          glib
          zlib
          openssl
          libX11
          libXcursor
          libXi
          libXrandr
        ];

        runtimeLibraryPath = pkgs.lib.makeLibraryPath (with pkgs; [
          wayland
          libxkbcommon
          libxcb
          wgpu-native
          vulkan-loader
          mesa
          libglvnd
          harfbuzz
          fontconfig
          freetype
          dbus
          glib
          zlib
          openssl
          libX11
          libXcursor
          libXi
          libXrandr
          stdenv.cc.cc.lib
        ]);

        # Self-contained prefix sysroot for Blood 0.0.21 external C package probes.
        # np_push_cc_prefix_headers trusts <prefix>/include and <prefix>/lib/clang
        # relative to BLOOD_CC=<prefix>/bin/blood-cc (dereferenced regular files).
        bloodCc = pkgs.runCommand "blood-cc" {
          nativeBuildInputs = [ pkgs.pkg-config ];
          buildInputs = bloodbirdCLibs;
        } ''
          mkdir -p "$out/bin" "$out/include" "$out/include/harfbuzz" "$out/include/freetype2" "$out/include/dbus-1.0" "$out/lib/clang"

          copy_inc() {
            local src="$1"
            local dst="$2"
            if [ -d "$src" ]; then
              cp -rL --no-preserve=mode,ownership "$src"/. "$dst"/
            fi
          }

          copy_inc "${pkgs.glibc.dev}/include" "$out/include"
          copy_inc "${pkgs.linuxHeaders}/include" "$out/include"
          copy_inc "${pkgs.wayland.dev}/include" "$out/include"
          copy_inc "${pkgs.libxkbcommon.dev}/include" "$out/include"
          copy_inc "${pkgs.libxcb.dev}/include" "$out/include"
          copy_inc "${pkgs.xorgproto}/include" "$out/include"
          copy_inc "${pkgs.wgpu-native.dev}/include" "$out/include"
          copy_inc "${pkgs.harfbuzz.dev}/include/harfbuzz" "$out/include"
          copy_inc "${pkgs.harfbuzz.dev}/include/harfbuzz" "$out/include/harfbuzz"
          copy_inc "${pkgs.freetype.dev}/include/freetype2" "$out/include"
          copy_inc "${pkgs.freetype.dev}/include/freetype2" "$out/include/freetype2"
          copy_inc "${pkgs.fontconfig.dev}/include" "$out/include"
          copy_inc "${pkgs.dbus.dev}/include/dbus-1.0" "$out/include"
          copy_inc "${pkgs.dbus.dev}/include/dbus-1.0" "$out/include/dbus-1.0"
          copy_inc "${pkgs.dbus.lib}/lib/dbus-1.0/include" "$out/include"
          copy_inc "${pkgs.dbus.lib}/lib/dbus-1.0/include" "$out/include/dbus-1.0"
          copy_inc "${pkgs.libX11.dev}/include" "$out/include"
          copy_inc "${pkgs.zlib.dev}/include" "$out/include"
          copy_inc "${pkgs.llvmPackages.clang-unwrapped.lib}/lib/clang" "$out/lib/clang"
          chmod -R u+w "$out/include" "$out/lib/clang"

          clang_res_inc="$(echo "$out"/lib/clang/*/include)"
          if [ ! -d "$clang_res_inc" ]; then
            echo "ERROR: clang resource include dir not found under $out/lib/clang" >&2
            exit 1
          fi

          extra_ldflags="$(pkg-config --libs wayland-client xkbcommon xcb xcb-randr harfbuzz fontconfig freetype2 dbus-1 2>/dev/null || true)"
          extra_ldflags="$extra_ldflags -L${pkgs.wgpu-native}/lib -lwgpu_native -Wl,-rpath,${pkgs.wgpu-native}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.wayland}/lib -Wl,-rpath,${pkgs.wayland}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.libxkbcommon}/lib -Wl,-rpath,${pkgs.libxkbcommon}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.libxcb}/lib -Wl,-rpath,${pkgs.libxcb}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.vulkan-loader}/lib -Wl,-rpath,${pkgs.vulkan-loader}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.harfbuzz}/lib -Wl,-rpath,${pkgs.harfbuzz}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.fontconfig.lib}/lib -Wl,-rpath,${pkgs.fontconfig.lib}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.freetype}/lib -Wl,-rpath,${pkgs.freetype}/lib"
          extra_ldflags="$extra_ldflags -L${pkgs.dbus.lib}/lib -Wl,-rpath,${pkgs.dbus.lib}/lib"
          extra_ldflags="$extra_ldflags -Wl,-rpath,${runtimeLibraryPath} -lm"

          cat > "$out/bin/blood-cc" <<EOF
#!${pkgs.python3}/bin/python3
import os
import sys

CLANG_UNWRAPPED = "${pkgs.llvmPackages.clang-unwrapped}/bin/clang"
CLANG_WRAPPED = "${pkgs.llvmPackages.clang}/bin/clang"
CLANG_RES_INC = "$clang_res_inc"
PREFIX_OUT = "$out"
EXTRA_LDFLAGS = "$extra_ldflags".split()

args = sys.argv[1:]
if any(a in ("-###", "--version", "-v", "-print-search-dirs", "-dumpmachine") for a in args):
    os.execv(CLANG_UNWRAPPED, ["clang", *args])

if any(a in ("-c", "-S", "-E", "-M", "-MM") for a in args):
    is_ir = any(a.endswith(".ll") or a.endswith(".bc") or a == "ir" for a in args)
    prefix = []
    if not is_ir:
        prefix = [
            "-nostdinc",
            "-isystem", CLANG_RES_INC,
            "-isystem", f"{PREFIX_OUT}/include",
            "-isystem", f"{PREFIX_OUT}/include/freetype2",
            "-isystem", f"{PREFIX_OUT}/include/harfbuzz",
            "-isystem", f"{PREFIX_OUT}/include/dbus-1.0",
        ]
    os.execv(CLANG_UNWRAPPED, ["clang", *prefix, "-Wno-unused-command-line-argument", *args])
else:
    os.execv(CLANG_WRAPPED, ["clang", "-Wno-unused-command-line-argument", *args, *EXTRA_LDFLAGS])
EOF
          chmod +x "$out/bin/blood-cc"
        '';
        bloodbirdApp = pkgs.writeShellScriptBin "bloodbird" ''
          set -euo pipefail
          export PATH="${pkgs.lib.makeBinPath [
            pkgs.llvmPackages.clang
            pkgs.llvmPackages.lld
            pkgs.pkg-config
            pkgs.python3
            pkgs.git
            pkgs.coreutils
          ]}:$HOME/.blood/bin:$PATH"
          export BLOOD_CC="${bloodCc}/bin/blood-cc"
          export LD_LIBRARY_PATH="${runtimeLibraryPath}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
          export BLOODBIRD_LD_LIBRARY_PATH="${runtimeLibraryPath}"

          if [ -x "$PWD/build/bloodbird" ] && [ -f "$PWD/workspace.blood" ] && [ -f "$PWD/apps/bloodbird/main.blood" ] && [ "$PWD/build/bloodbird" -nt "$PWD/apps/bloodbird/main.blood" ]; then
            exec "$PWD/build/bloodbird" "$@"
          fi

          cache_dir="''${XDG_CACHE_HOME:-$HOME/.cache}/bloodbird/$(basename "${self}")"
          bin="$cache_dir/bloodbird"

          if [ ! -x "$bin" ]; then
            if ! command -v blood >/dev/null 2>&1; then
              echo "ERROR: blood toolchain not found in PATH or $HOME/.blood/bin" >&2
              exit 1
            fi
            mkdir -p "$cache_dir"
            src="$cache_dir/src"
            rm -rf "$src"
            cp -r "${self}" "$src"
            chmod -R u+w "$src"
            (cd "$src" && blood build bloodbird.main --opt 2 -o "$bin.tmp")
            mv "$bin.tmp" "$bin"
            rm -rf "$src"
          fi

          exec "$bin" "$@"
        '';
      in
      {
        packages.default = bloodbirdApp;

        apps.default = {
          type = "app";
          program = "${bloodbirdApp}/bin/bloodbird";
        };

        devShells.default = pkgs.mkShell {
          nativeBuildInputs = [
            pkgs.llvmPackages.clang
            pkgs.llvmPackages.lld
            pkgs.llvmPackages.compiler-rt
            pkgs.pkg-config
            pkgs.python3
            pkgs.git
            bloodCc
          ];
          buildInputs = bloodbirdCLibs;
          shellHook = ''
            export PATH="$HOME/.blood/bin:$PATH"
            export BLOOD_CC="${bloodCc}/bin/blood-cc"
            export LD_LIBRARY_PATH="${runtimeLibraryPath}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
            export BLOODBIRD_LD_LIBRARY_PATH="${runtimeLibraryPath}"
          '';
        };
      });
}
