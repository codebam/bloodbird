# Bloodbird — Blood Coding Rules & Port Guide

Bloodbird is a 1:1 port of upstream `LadybirdBrowser/ladybird` (commit in `UPSTREAM_REV`) to **Blood 0.0.21**.
Upstream reference source sits read-only in `upstream/ladybird/` (gitignored).

## 1. Rust-to-Blood Trap Table (READ FIRST)

Blood is **NOT Rust**. Do not guess Rust syntax.

| Concept | WRONG (Rust) | RIGHT (Blood) |
|---|---|---|
| Path separator | `Option::Some(x)`, `Vec::new()` | `Option.Some(x)` or `.Some(x)`, `Vec.new()` |
| Imports | `use std::collections::HashMap;` | **No imports.** Use full dot paths (`std.text.join(...)`) or bare `@prelude` types (`Vec`, `Map`, `Set`, `Option`, `Result`). |
| Mutable local | `let mut x = 0;` | `let x = 0u64` (`let` is ALWAYS mutable; `let mut` is a syntax error). |
| Block comments | `/* comment */` | **Forbidden** (`syntax_error`). Use `//` or `///` only. |
| Semicolons | Required everywhere | Omit `;` at end of statements (newlines terminate). |
| Type casts | `x as u64`, `n as f64` | **No `as` operator.** Use `.to_u64()`, `.to_i64()`, `.to_u32()`, `.to_i32()`, `.to_u8()`, `.to_f64()`, `.to_f32()`. |
| Attributes / derives | `#[derive(Clone, Copy)]` | `@derive(Copy)`, `@derive(Eq, Hash, Copy)` — **NEVER** derive `Clone` (`.clone()` is built in). |
| Mut/move params | `fn f(&mut self, x: &mut T)` | `fn f(mut self, mut x: T)` and **repeat at call site**: `f(mut x)`. |
| Move into sink | `v.push(item)`, `m.insert(k, v)` | `v.push(move item)`, `m.insert(move k, move v)` (unless `Copy`). |
| Length | `v.len`, `s.len` | `v.len()`, `s.len()` (method call, returns `u64`). |
| Pattern `if let` | `if let Some(v) = opt { ... }` | `if opt is .Some(v) { ... }` or `let .Some(v) = opt else { return }` |
| Match arm | `Some(x) =>` | `.Some(x) =>` (leading dot on enum variants). |
| String / collections | `String`, `HashMap`, `HashSet`, `usize` | `str` / `std.bytes.Bytes`, `Map<K, V>`, `Set<T>`, `u64` / `i64`. |
| Iteration | `v.iter()`, `m.iter()` | **No `.iter()`.** Use `for x in v`, `for x in mut v`, `for x in move v`, `m.for_each { (k, v) => ... }`. |
| Return + effects order | `fn f() fails { E } -> T` | `fn f() -> T needs { S } fails { E }`. |
| Assertions | `assert_eq!(a, b)` | `assert a == b` (in `test` blocks). |
| Reserved keywords | `let region = ...`, `let recur = ...` | Rename (`rect`, `box_`) or escape (`r#region`). |
| Untyped literals | `let x = 0` (ambiguous) | Suffix or annotate: `0u64`, `0u32`, `0i32`, `1.0f64`. |
| String interpolation | `format!("{} {}", a, b)` | `"$a $b"` or `"a=${expr}"`. |
| Signed-to-unsigned | `n.to_u64()` when `n < 0` | Wraps silently! Clamp first: `std.num.max(n, 0).to_u64()`. |
| String slicing | `s[a..b]` | Traps on non-UTF-8 boundary! Scan with `.byte(i)` or `std.text.decode_char`. |

## 2. Package Map (Ladybird -> Bloodbird)

| Upstream | Bloodbird Package | Role |
|---|---|---|
| `Libraries/LibURL` | `pkg/liburl` | WHATWG URL parser, serializer, origin, percent coding |
| `Libraries/LibHTTP` + `Services/RequestServer` | `pkg/libhttp` | Fetch over Blood `http`/`http.tls`/`std.sys.Fs`/`data:`/`about:` |
| `Libraries/LibWeb/HTML` + `LibWeb/DOM` | `pkg/libhtml` | HTML5 tokenizer, tree builder, arena DOM, DOM dump |
| `Libraries/LibWeb/CSS` | `pkg/libcss` | CSS parser, colors, UA defaults, cascade & inheritance |
| `Libraries/LibJS` | `pkg/libjs` | JS lexer, parser, AST/VM runtime, built-ins, DOM hooks |
| `Libraries/LibGfx` | `pkg/libgfx` | DisplayList, software RGBA rasterizer, bitmap font, PNG/SVG/image |
| `Libraries/LibWeb/Layout` + `Painting` + `Page` | `pkg/libweb` | Layout engine, hit testing, JS DOM bridge, Page lifecycle |
| `UI/` + `Services/WebContent` | `apps/bloodbird` | Headless CLI + native `pkg/ui` Wayland browser |

## 3. Commands

Always run inside `nix develop`:
```sh
nix develop -c bash -lc 'blood check'
nix develop -c bash -lc 'blood test'
nix develop -c bash -lc 'blood lint'
nix develop -c bash -lc 'blood build bloodbird.main --opt -o ./build/bloodbird'
```

## 4. Non-Negotiables for Subagents
- Every `.blood` file starts with `namespace <pkg>;` (or `namespace <pkg>.<submod>;`).
- Sibling test files are named `*_tests.blood` (or inline `test "..." { ... }` blocks).
- Keep code clean, zero warnings, pass `blood check` + `blood test` in your assigned package(s) before reporting done.
- Do NOT touch files outside your assigned package directory.
- Do NOT touch `DP-1` or call `config.save`.
- `vendor/ui`, `vendor/ui_app`, and `vendor/ui_*` are vendored Blood `0.0.21` official packages as local workspace members because Blood `0.0.21` passes `-fno-gnu-inline-asm` to external packages while its own `pkg/ui/linux/ui_linux.h` uses `__asm__(".section .deplibs,...")`. Remove `vendor/` once upstream Blood removes `__asm__` from `UI_LINUX_DEP_LIB`.
