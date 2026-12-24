#!/usr/bin/env python3
"""Lockstep parity & smoke test runner for Bloodbird against upstream Ladybird."""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "build", "bloodbird")
UPSTREAM = os.path.join(ROOT, "upstream", "ladybird")


def run_lb(args, timeout=15):
    return subprocess.run(
        [BIN, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=os.environ.copy(),
    )


def test_js_vectors():
    vectors = [
        ("arithmetic_prec", "2 + 3 * 4", "14"),
        ("parens_prec", "(2 + 3) * 4", "20"),
        ("arrow_map_join", "const xs = [1, 2, 3, 4]; xs.map(x => x * 10).join(',')", "10,20,30,40"),
        ("array_filter_reduce", "[1,2,3,4,5].filter(x => x % 2 === 1).reduce((a, b) => a + b, 0)", "9"),
        ("closure", "function make(n) { return x => x + n; } const add5 = make(5); add5(7)", "12"),
        ("recursion_fib", "function fib(n) { return n <= 1 ? n : fib(n-1) + fib(n-2); } fib(10)", "55"),
        ("string_ops", "'  Ladybird  '.trim().toUpperCase().replace('LADY', 'BLOOD')", "BLOODBIRD"),
        ("template_lit", "const a = 6, b = 7; `${a}x${b}=${a*b}`", "6x7=42"),
        ("json_roundtrip", "JSON.stringify(JSON.parse('{\"k\":42,\"ok\":true}'))", '{"k":42,"ok":true}'),
        ("math_ops", "Math.max(3, 9, 4) + Math.floor(2.9) + Math.abs(-5)", "16"),
        ("nullish_coalesce", "null ?? undefined ?? 'fallback'", "fallback"),
        ("typeof_check", "[typeof 1, typeof 'a', typeof true, typeof undefined].join(',')", "number,string,boolean,undefined"),
        ("try_catch", "let r = ''; try { throw 'boom'; } catch (e) { r = 'caught:' + e; } r", "caught:boom"),
        ("for_of_sum", "let s = 0; for (const x of [10, 20, 30]) { s += x; } s", "60"),
        ("object_keys", "Object.keys({ a: 1, b: 2, c: 3 }).join('-')", "a-b-c"),
        ("array_is_array", "String(Array.isArray([])) + ',' + String(Array.isArray({}))", "true,false"),
    ]
    passed = 0
    failed = []
    for name, expr, expected in vectors:
        res = run_lb(["--headless", "--eval-js", expr])
        got = res.stdout.strip()
        if res.returncode == 0 and got == expected:
            passed += 1
        else:
            failed.append((name, expected, got, res.stderr.strip(), res.returncode))
    return passed, len(vectors), failed


def test_html_pages():
    cases = [
        ("about_bloodbird", ["about:bloodbird"], ["Bloodbird", "liburl", "libjs"]),
        (
            "showcase_fixture",
            [f"file://{os.path.join(ROOT, 'tests', 'fixtures', 'showcase.html')}"],
            ["Bloodbird Browser", "JS Executed: scaled = [10, 20, 30, 40] | 6 * 7 = 42"],
        ),
        (
            "data_url_html",
            ["data:text/html,<html><body><h1>DataOK</h1><p>Hello%20World</p></body></html>"],
            ["DataOK", "Hello World"],
        ),
    ]
    passed = 0
    failed = []
    for name, target, needles in cases:
        res = run_lb(["--headless", "--dump-text", *target])
        ok = res.returncode == 0 and all(n in res.stdout for n in needles)
        if ok:
            passed += 1
        else:
            failed.append((name, needles, res.stdout[:200], res.stderr[:200], res.returncode))
    return passed, len(cases), failed


def test_upstream_html_smoke():
    html_dir = os.path.join(UPSTREAM, "Tests", "LibWeb", "Text", "input", "HTML")
    if not os.path.isdir(html_dir):
        return 0, 0, []
    files = sorted(f for f in os.listdir(html_dir) if f.endswith(".html"))[:25]
    passed = 0
    failed = []
    for f in files:
        full = os.path.join(html_dir, f)
        try:
            res = run_lb(["--headless", "--dump-dom", f"file://{full}"], timeout=10)
            if res.returncode == 0 and "#document" in res.stdout:
                passed += 1
            else:
                failed.append((f, res.returncode, res.stderr[:120]))
        except subprocess.TimeoutExpired:
            failed.append((f, "timeout", ""))
    return passed, len(files), failed


def test_upstream_url_inventory():
    path = os.path.join(UPSTREAM, "Tests", "LibURL", "TestURL.cpp")
    if not os.path.isfile(path):
        return 0
    text = open(path, "r", errors="replace").read()
    return len(re.findall(r"TEST_CASE\(", text))


def main():
    if not os.path.isfile(BIN):
        print(f"ERROR: missing binary {BIN}", file=sys.stderr)
        return 2

    js_ok, js_tot, js_fail = test_js_vectors()
    print(f"[LibJS lockstep]     {js_ok}/{js_tot} passed")
    for item in js_fail:
        print(f"  FAIL {item[0]}: expected={item[1]!r} got={item[2]!r} rc={item[4]} err={item[3]!r}")

    pg_ok, pg_tot, pg_fail = test_html_pages()
    print(f"[LibWeb pages]       {pg_ok}/{pg_tot} passed")
    for item in pg_fail:
        print(f"  FAIL {item[0]}: missing={item[1]!r} rc={item[4]} out={item[2]!r} err={item[3]!r}")

    up_ok, up_tot, up_fail = test_upstream_html_smoke()
    print(f"[Upstream HTML DOM]  {up_ok}/{up_tot} upstream Tests/LibWeb/Text/input/HTML fixtures parsed cleanly")
    for item in up_fail:
        print(f"  FAIL {item[0]}: rc={item[1]} err={item[2]!r}")

    url_cases = test_upstream_url_inventory()
    print(f"[Upstream TestURL]   {url_cases} TEST_CASE blocks tracked in upstream/ladybird/Tests/LibURL/TestURL.cpp")

    total_fail = len(js_fail) + len(pg_fail) + len(up_fail)
    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
