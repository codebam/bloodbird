#!/usr/bin/env python3
"""Lockstep parity & smoke test runner for Bloodbird against upstream Ladybird."""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "build", "bloodbird")
UPSTREAM = os.path.join(ROOT, "upstream", "ladybird")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")

LAYOUT_RE = re.compile(
    r'^(\s*)(\w+)\s+(<[^>]+>)\s+at\s+\((-?[\d.]+),(-?[\d.]+)\)\s+size\s+([\d.]+)x([\d.]+)(?:\s+"(.*)")?$'
)


class DomNode:
    def __init__(self, line, indent, parent=None):
        self.line = line.strip()
        self.indent = indent
        self.parent = parent
        self.children = []
        if self.line.startswith("#text "):
            self.tag = "#text"
            self.attrs = ""
            m = re.match(r'^#text\s+"(.*)"$', self.line)
            self.text = m.group(1) if m else self.line[6:]
        elif self.line.startswith("#"):
            self.tag = self.line
            self.attrs = ""
            self.text = ""
        elif self.line.startswith("<") and self.line.endswith(">"):
            inner = self.line[1:-1]
            parts = inner.split(None, 1)
            self.tag = parts[0]
            self.attrs = parts[1] if len(parts) > 1 else ""
            self.text = ""
        else:
            self.tag = self.line
            self.attrs = ""
            self.text = ""

    def iter_descendants(self):
        for ch in self.children:
            yield ch
            yield from ch.iter_descendants()

    def find_all(self, tag):
        return [n for n in self.iter_descendants() if n.tag == tag]

    def has_ancestor(self, tag):
        cur = self.parent
        while cur is not None:
            if cur.tag == tag:
                return True
            cur = cur.parent
        return False

    def find_text(self, needle):
        return [n for n in self.iter_descendants() if n.tag == "#text" and needle in n.text]


def parse_dom_tree(stdout):
    root = DomNode("#root", -1)
    stack = [root]
    for raw in stdout.splitlines():
        if not raw.strip():
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        while len(stack) > 1 and stack[-1].indent >= indent:
            stack.pop()
        node = DomNode(raw, indent, parent=stack[-1])
        stack[-1].children.append(node)
        stack.append(node)
    return root


class LayoutNode:
    def __init__(self, indent, kind, tag, x, y, w, h, text, parent=None):
        self.indent = indent
        self.kind = kind
        self.tag = tag
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.text = text
        self.parent = parent
        self.children = []

    def iter_descendants(self):
        for ch in self.children:
            yield ch
            yield from ch.iter_descendants()

    def find_text_runs(self, needle):
        return [
            n
            for n in self.iter_descendants()
            if n.kind == "TextRun" and n.text is not None and needle in n.text
        ]


def parse_layout_tree(stdout):
    root = LayoutNode(-1, "Root", "<root>", 0.0, 0.0, 0.0, 0.0, None)
    stack = [root]
    for raw in stdout.splitlines():
        m = LAYOUT_RE.match(raw)
        if not m:
            continue
        indent = len(m.group(1))
        kind = m.group(2)
        tag = m.group(3)
        x, y = float(m.group(4)), float(m.group(5))
        w, h = float(m.group(6)), float(m.group(7))
        text = m.group(8)
        while len(stack) > 1 and stack[-1].indent >= indent:
            stack.pop()
        node = LayoutNode(indent, kind, tag, x, y, w, h, text, parent=stack[-1])
        stack[-1].children.append(node)
        stack.append(node)
    return root


def run_lb(args, timeout=15):
    return subprocess.run(
        [BIN, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=os.environ.copy(),
    )


def discover_ladybird():
    """Find upstream Ladybird headless browser and standalone js binaries."""
    lb_bin = os.environ.get("LADYBIRD_BIN") or shutil.which("Ladybird") or shutil.which("ladybird")
    js_bin = os.environ.get("LADYBIRD_JS_BIN") or shutil.which("js")
    if not lb_bin or not js_bin:
        for path in sorted(glob.glob("/nix/store/*-ladybird-*/bin/*"), reverse=True):
            base = os.path.basename(path)
            if base == "Ladybird" and not lb_bin and os.access(path, os.X_OK):
                lb_bin = path
            elif base == "js" and not js_bin and os.access(path, os.X_OK):
                js_bin = path
    return lb_bin, js_bin


def run_ladybird_js(js_bin, expr, print_last=True, timeout=10):
    env = os.environ.copy()
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    flags = ["-i", "-r"]
    if print_last:
        flags.append("-l")
    return subprocess.run(
        [js_bin, *flags, "-c", expr],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def run_ladybird_headless(lb_bin, mode, target, timeout=20):
    """Run upstream Ladybird strictly headless (no display, offscreen Qt)."""
    env = os.environ.copy()
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    env["QT_QPA_PLATFORM"] = "offscreen"
    return subprocess.run(
        [lb_bin, f"--headless={mode}", "--temporary-profile", target],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def approx(a, b, tol=2.0):
    return abs(a - b) <= tol


def fixture_url(name):
    return f"file://{os.path.join(FIXTURES, name)}"


# ---------------------------------------------------------------------------
# Baseline Suite (Phase 1 parity — must remain 100% passing)
# ---------------------------------------------------------------------------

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
            failed.append((name, f"expected={expected!r} got={got!r} rc={res.returncode} err={res.stderr.strip()!r}"))
    return passed, len(vectors), failed, vectors


def test_html_pages():
    cases = [
        ("about_bloodbird", ["about:bloodbird"], ["Bloodbird", "liburl", "libjs"]),
        (
            "showcase_fixture",
            [fixture_url("showcase.html")],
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
            failed.append((name, f"missing={needles!r} rc={res.returncode} out={res.stdout[:200]!r} err={res.stderr[:200]!r}"))
    return passed, len(cases), failed


def test_upstream_html_smoke(limit=25):
    html_dir = os.path.join(UPSTREAM, "Tests", "LibWeb", "Text", "input", "HTML")
    if not os.path.isdir(html_dir):
        return 0, 0, []
    files = sorted(f for f in os.listdir(html_dir) if f.endswith(".html"))[:limit]
    passed = 0
    failed = []
    for f in files:
        full = os.path.join(html_dir, f)
        try:
            res = run_lb(["--headless", "--dump-dom", f"file://{full}"], timeout=10)
            if res.returncode == 0 and "#document" in res.stdout:
                passed += 1
            else:
                failed.append((f, f"rc={res.returncode} err={res.stderr[:120]!r}"))
        except subprocess.TimeoutExpired:
            failed.append((f, "timeout"))
    return passed, len(files), failed


def test_upstream_url_inventory():
    path = os.path.join(UPSTREAM, "Tests", "LibURL", "TestURL.cpp")
    if not os.path.isfile(path):
        return 0
    text = open(path, "r", errors="replace").read()
    return len(re.findall(r"TEST_CASE\(", text))


# ---------------------------------------------------------------------------
# Phase 2 Suite — HTML5 Tree Construction & Foreign Content
# ---------------------------------------------------------------------------

def check_adoption_bi(tree):
    t1 = [n for n in tree.find_text("1") if n.text.strip() == "1"]
    t2 = [n for n in tree.find_text("2") if n.text.strip() == "2"]
    if not t1 or not t2:
        return False, f"missing text nodes t1={len(t1)} t2={len(t2)}"
    ok1 = t1[0].has_ancestor("b") and t1[0].has_ancestor("i")
    ok2 = t2[0].has_ancestor("i") and not t2[0].has_ancestor("b")
    if ok1 and ok2:
        return True, ""
    return False, f"t1(b={t1[0].has_ancestor('b')},i={t1[0].has_ancestor('i')}) t2(b={t2[0].has_ancestor('b')},i={t2[0].has_ancestor('i')})"


def check_nested_anchors(tree):
    anchors = tree.find_all("a")
    if len(anchors) < 2:
        return False, f"expected >=2 <a> elements, got {len(anchors)}"
    nested = [a for a in anchors if a.has_ancestor("a")]
    if nested:
        return False, f"found nested <a> inside <a>: {[a.line for a in nested]}"
    return True, ""


def check_foster_parenting(tree, needle):
    texts = tree.find_text(needle)
    tables = tree.find_all("table")
    if not texts or not tables:
        return False, f"missing text={len(texts)} or table={len(tables)}"
    t = texts[0]
    tbl = tables[0]
    if t.has_ancestor("table"):
        return False, f"#text {needle!r} still inside <table>"
    if t.parent is not tbl.parent:
        return False, f"#text parent={t.parent.tag if t.parent else None} != table parent={tbl.parent.tag if tbl.parent else None}"
    sibs = t.parent.children
    if sibs.index(t) >= sibs.index(tbl):
        return False, f"#text {needle!r} not placed before <table>"
    return True, ""


def check_foreign_svg(tree):
    svgs = tree.find_all("svg")
    if not svgs:
        return False, "missing <svg>"
    svg = svgs[0]
    if 'viewBox="0 0 100 100"' not in svg.attrs:
        return False, f"viewBox case not preserved: <{svg.tag} {svg.attrs}>"
    direct_tags = [c.tag for c in svg.children]
    if "rect" not in direct_tags or "circle" not in direct_tags:
        return False, f"<rect>/<circle> not direct sibling children of <svg>: {direct_tags}"
    return True, ""


def test_phase2(expanded_html_count=55):
    cases = []

    def run_dom_case(name, target, checker):
        res = run_lb(["--headless", "--dump-dom", target])
        if res.returncode != 0:
            return (name, False, f"rc={res.returncode} err={res.stderr[:120]!r}")
        tree = parse_dom_tree(res.stdout)
        ok, detail = checker(tree)
        return (name, ok, detail)

    cases.append(run_dom_case(
        "adoption_agency_bi",
        "data:text/html,<b><i>1</b>2</i>",
        check_adoption_bi,
    ))
    cases.append(run_dom_case(
        "adoption_agency_nested_anchors",
        'data:text/html,<a href="1">a<a href="2">b</a>c</a>',
        check_nested_anchors,
    ))
    cases.append(run_dom_case(
        "foster_parenting_table",
        "data:text/html,<table>foster<tr><td>cell</td></tr></table>",
        lambda t: check_foster_parenting(t, "foster"),
    ))
    cases.append(run_dom_case(
        "foreign_svg_viewbox",
        'data:text/html,<svg viewBox="0 0 100 100"><rect/><circle/></svg>',
        check_foreign_svg,
    ))

    # Fixture file checks (html5_edge.html)
    edge_url = fixture_url("html5_edge.html")
    edge_res = run_lb(["--headless", "--dump-dom", edge_url])
    if edge_res.returncode != 0:
        cases.append(("html5_edge_fixture", False, f"rc={edge_res.returncode} err={edge_res.stderr[:120]!r}"))
    else:
        edge_tree = parse_dom_tree(edge_res.stdout)
        subchecks = [
            ("fixture_adoption_bi", check_adoption_bi(edge_tree)),
            ("fixture_nested_anchors", check_nested_anchors(edge_tree)),
            ("fixture_foster_table", check_foster_parenting(edge_tree, "foster-before")),
            ("fixture_svg_viewbox", check_foreign_svg(edge_tree)),
        ]
        for sname, (ok, detail) in subchecks:
            cases.append((sname, ok, detail))

    passed = sum(1 for _, ok, _ in cases if ok)
    failed = [(name, detail) for name, ok, detail in cases if not ok]

    up_ok, up_tot, up_fail = test_upstream_html_smoke(limit=expanded_html_count)
    return passed, len(cases), failed, (up_ok, up_tot, up_fail)


# ---------------------------------------------------------------------------
# Phase 3 Suite — CSS Grid, calc(), @layer, ::before/::after, z-index/position
# ---------------------------------------------------------------------------

def test_phase3():
    cases = []

    grid_url = fixture_url("grid_calc_layers.html")
    layout_res = run_lb(["--headless", "--dump-layout", grid_url])
    if layout_res.returncode != 0:
        for n in ("grid_tracks_1fr_2fr_gap", "calc_width_50pct_minus_20", "position_abs_offsets"):
            cases.append((n, False, f"rc={layout_res.returncode} err={layout_res.stderr[:120]!r}"))
    else:
        ltree = parse_layout_tree(layout_res.stdout)

        # 1. Grid: 610px container, 1fr 2fr, gap 10px -> track1=200px @ x=0, track2=400px @ x=210
        ga = ltree.find_text_runs("GRID-A")
        gb = ltree.find_text_runs("GRID-B")
        if not ga or not gb or not ga[0].parent or not gb[0].parent:
            cases.append(("grid_tracks_1fr_2fr_gap", False, "GRID-A or GRID-B box missing from layout tree"))
        else:
            ba, bb = ga[0].parent, gb[0].parent
            ok = (
                approx(ba.w, 200.0)
                and approx(bb.w, 400.0)
                and approx(bb.x - ba.x, 210.0)
                and approx(ba.y, bb.y)
            )
            detail = "" if ok else f"A=({ba.x},{ba.y},{ba.w}x{ba.h}) B=({bb.x},{bb.y},{bb.w}x{bb.h}) expected A.w=200 B.w=400 dx=210 dy=0"
            cases.append(("grid_tracks_1fr_2fr_gap", ok, detail))

        # 2. calc(): width: calc(50% - 20px) inside 400px parent -> 180px
        cc = ltree.find_text_runs("CALC-180")
        if not cc or not cc[0].parent:
            cases.append(("calc_width_50pct_minus_20", False, "CALC-180 box missing from layout tree"))
        else:
            bc = cc[0].parent
            ok = approx(bc.w, 180.0)
            detail = "" if ok else f"calc box width={bc.w} expected=180.0"
            cases.append(("calc_width_50pct_minus_20", ok, detail))

        # 3. position: relative/absolute + z-index boxes
        sl = ltree.find_text_runs("LOW")
        sh = ltree.find_text_runs("HIGH")
        if not sl or not sh or not sl[0].parent or not sh[0].parent:
            cases.append(("position_abs_offsets", False, "LOW/HIGH boxes missing from layout tree"))
        else:
            bl, bh = sl[0].parent, sh[0].parent
            ok = (
                approx(bl.w, 100.0)
                and approx(bl.h, 50.0)
                and approx(bh.w, 120.0)
                and approx(bh.h, 50.0)
                and approx(bh.x - bl.x, 30.0)
                and approx(bh.y - bl.y, 15.0)
            )
            detail = "" if ok else f"LOW=({bl.x},{bl.y},{bl.w}x{bl.h}) HIGH=({bh.x},{bh.y},{bh.w}x{bh.h}) expected dx=30 dy=15"
            cases.append(("position_abs_offsets", ok, detail))

    # 4. @layer normal cascade (higher layer beats lower layer despite higher specificity;
    #    control div verifies @layer blocks are actually parsed and applied)
    layer_normal_html = (
        "data:text/html,<style>"
        "@layer base, override;"
        "@layer override { .ln { display: block; } }"
        "@layer base { div.ln { display: none; } .lctrl { display: none; } }"
        "</style><div class='ln'>LAYER-NORMAL-OK</div><div class='lctrl'>SHOULD-HIDE</div>"
    )
    res_ln = run_lb(["--headless", "--dump-text", layer_normal_html])
    ok_ln = (
        res_ln.returncode == 0
        and "LAYER-NORMAL-OK" in res_ln.stdout
        and "SHOULD-HIDE" not in res_ln.stdout
    )
    cases.append((
        "layer_cascade_normal",
        ok_ln,
        "" if ok_ln else f"expected LAYER-NORMAL-OK only, got={res_ln.stdout.strip()!r} rc={res_ln.returncode}",
    ))

    # 5. @layer !important reversal (earlier layer !important beats later layer !important;
    #    control div verifies @layer !important blocks are actually parsed and applied)
    layer_imp_html = (
        "data:text/html,<style>"
        "@layer base, override;"
        "@layer override { .li { display: none !important; } .lctrl-imp { display: none !important; } }"
        "@layer base { .li { display: block !important; } }"
        "</style><div class='li'>LAYER-IMPORTANT-OK</div><div class='lctrl-imp'>SHOULD-HIDE-IMP</div>"
    )
    res_li = run_lb(["--headless", "--dump-text", layer_imp_html])
    ok_li = (
        res_li.returncode == 0
        and "LAYER-IMPORTANT-OK" in res_li.stdout
        and "SHOULD-HIDE-IMP" not in res_li.stdout
    )
    cases.append((
        "layer_cascade_important",
        ok_li,
        "" if ok_li else f"expected LAYER-IMPORTANT-OK only, got={res_li.stdout.strip()!r} rc={res_li.returncode}",
    ))

    # 6. ::before / ::after pseudo-element content rendering
    text_res = run_lb(["--headless", "--dump-text", grid_url])
    if text_res.returncode != 0:
        cases.append(("pseudo_before_after", False, f"rc={text_res.returncode} err={text_res.stderr[:120]!r}"))
    else:
        txt = text_res.stdout
        i_b = txt.find("[BEFORE]")
        i_m = txt.find("MID")
        i_a = txt.find("[AFTER]")
        ok_p = i_b != -1 and i_m != -1 and i_a != -1 and (i_b < i_m < i_a)
        detail = "" if ok_p else f"indices BEFORE={i_b} MID={i_m} AFTER={i_a}"
        cases.append(("pseudo_before_after", ok_p, detail))

    passed = sum(1 for _, ok, _ in cases if ok)
    failed = [(name, detail) for name, ok, detail in cases if not ok]
    return passed, len(cases), failed


# ---------------------------------------------------------------------------
# Phase 3B Suite (Wave 2) — Floats, Clear, Tables/colspan, :nth-child,
#                           overflow: hidden, transform: translate, box-shadow
# ---------------------------------------------------------------------------

def test_phase3b():
    cases = []

    url = fixture_url("floats_tables_nth.html")
    layout_res = run_lb(["--headless", "--dump-layout", url])
    text_res = run_lb(["--headless", "--dump-text", url])

    if layout_res.returncode != 0:
        err = f"rc={layout_res.returncode} err={layout_res.stderr[:120]!r}"
        for n in (
            "float_left_box_size",
            "float_clear_left_order",
            "table_colspan_width",
            "overflow_hidden_rect",
            "transform_translate_rect",
            "box_shadow_card_rect",
        ):
            cases.append((n, False, err))
    else:
        ltree = parse_layout_tree(layout_res.stdout)

        def box_for(needle):
            runs = ltree.find_text_runs(needle)
            if not runs or not runs[0].parent:
                return None
            return runs[0].parent

        # 1. Float left box dimensions (120x60)
        b_float = box_for("FLOAT-L")
        if not b_float:
            cases.append(("float_left_box_size", False, "FLOAT-L box missing from layout tree"))
        else:
            ok = approx(b_float.w, 120.0) and approx(b_float.h, 60.0)
            detail = "" if ok else f"FLOAT-L=({b_float.x},{b_float.y},{b_float.w}x{b_float.h}) expected 120x60"
            cases.append(("float_left_box_size", ok, detail))

        # 2. clear: left block starts at or below float bottom edge
        b_clear = box_for("CLEARED")
        if not b_float or not b_clear:
            cases.append(("float_clear_left_order", False, "FLOAT-L or CLEARED box missing from layout tree"))
        else:
            ok = b_clear.y >= (b_float.y + b_float.h - 2.0)
            detail = (
                ""
                if ok
                else f"CLEARED.y={b_clear.y} < FLOAT-L bottom={b_float.y + b_float.h} (y={b_float.y}, h={b_float.h})"
            )
            cases.append(("float_clear_left_order", ok, detail))

        # 3. Table colspan="2" header cell width >= 2x single column width
        b_span = box_for("SpanHdr")
        b_cell = box_for("R1C1")
        if not b_span or not b_cell:
            cases.append(("table_colspan_width", False, "SpanHdr or R1C1 box missing from layout tree"))
        else:
            ok = b_cell.w > 0 and b_span.w >= (2.0 * b_cell.w - 2.0)
            detail = (
                ""
                if ok
                else f"SpanHdr.w={b_span.w} R1C1.w={b_cell.w} expected SpanHdr.w >= 2 * R1C1.w"
            )
            cases.append(("table_colspan_width", ok, detail))

        # 4. overflow: hidden box rect (100x40)
        b_clip = box_for("CLIP-BOX")
        if not b_clip:
            cases.append(("overflow_hidden_rect", False, "CLIP-BOX box missing from layout tree"))
        else:
            ok = approx(b_clip.w, 100.0) and approx(b_clip.h, 40.0)
            detail = "" if ok else f"CLIP-BOX=({b_clip.x},{b_clip.y},{b_clip.w}x{b_clip.h}) expected 100x40"
            cases.append(("overflow_hidden_rect", ok, detail))

        # 5. transform: translate(20px, 10px) box offset vs reference box
        b_ref = box_for("T-REF")
        b_shift = box_for("T-SHIFT")
        if not b_ref or not b_shift:
            cases.append(("transform_translate_rect", False, "T-REF or T-SHIFT box missing from layout tree"))
        else:
            ok = (
                approx(b_ref.w, 100.0)
                and approx(b_ref.h, 30.0)
                and approx(b_shift.w, 100.0)
                and approx(b_shift.h, 30.0)
                and approx(b_shift.x - b_ref.x, 20.0)
                and approx(b_shift.y - b_ref.y, 10.0)
            )
            detail = (
                ""
                if ok
                else (
                    f"T-REF=({b_ref.x},{b_ref.y},{b_ref.w}x{b_ref.h}) "
                    f"T-SHIFT=({b_shift.x},{b_shift.y},{b_shift.w}x{b_shift.h}) expected dx=20 dy=10 100x30"
                )
            )
            cases.append(("transform_translate_rect", ok, detail))

        # 6. box-shadow card rect (180x48)
        b_shadow = box_for("SHADOW-CARD")
        if not b_shadow:
            cases.append(("box_shadow_card_rect", False, "SHADOW-CARD box missing from layout tree"))
        else:
            ok = approx(b_shadow.w, 180.0) and approx(b_shadow.h, 48.0)
            detail = (
                ""
                if ok
                else f"SHADOW-CARD=({b_shadow.x},{b_shadow.y},{b_shadow.w}x{b_shadow.h}) expected 180x48"
            )
            cases.append(("box_shadow_card_rect", ok, detail))

    # 7. Table header + multi-row text ordering
    if text_res.returncode != 0:
        cases.append(("table_rows_text_order", False, f"rc={text_res.returncode} err={text_res.stderr[:120]!r}"))
    else:
        txt = text_res.stdout
        tokens = ["SpanHdr", "R1C1", "R1C2", "R2C1", "R2C2", "R3C1", "R3C2"]
        indices = [txt.find(tok) for tok in tokens]
        ok_t = all(idx != -1 for idx in indices) and indices == sorted(indices)
        detail = "" if ok_t else f"indices={dict(zip(tokens, indices))}"
        cases.append(("table_rows_text_order", ok_t, detail))

    # 8. :nth-child(odd) / :nth-child(even) selector matching check
    nth_html = (
        "data:text/html,<style>"
        "li:nth-child(odd) { display: none; }"
        "li:nth-child(even) { display: block; }"
        "</style><ul><li>ODD1</li><li>EVEN2</li><li>ODD3</li><li>EVEN4</li></ul>"
    )
    res_nth = run_lb(["--headless", "--dump-text", nth_html])
    ok_nth = (
        res_nth.returncode == 0
        and "EVEN2" in res_nth.stdout
        and "EVEN4" in res_nth.stdout
        and "ODD1" not in res_nth.stdout
        and "ODD3" not in res_nth.stdout
    )
    cases.append((
        "nth_child_odd_even",
        ok_nth,
        "" if ok_nth else f"expected EVEN2/EVEN4 only, got={res_nth.stdout.strip()!r} rc={res_nth.returncode}",
    ))

    passed = sum(1 for _, ok, _ in cases if ok)
    failed = [(name, detail) for name, ok, detail in cases if not ok]
    return passed, len(cases), failed


# ---------------------------------------------------------------------------
# Phase 4 Suite — ES6 classes, Promises/async/await, RegExp, Map/Set/Error
# ---------------------------------------------------------------------------

PHASE4_JS_VECTORS = [
    # ES6 class / extends / super / static / instanceof / Object.create
    (
        "es6_class_basic",
        "class Point { constructor(x, y) { this.x = x; this.y = y; } sum() { return this.x + this.y; } } new Point(3, 4).sum()",
        "7",
    ),
    (
        "es6_class_extends_super",
        "class A { constructor(v) { this.v = v; } f() { return this.v * 2; } } class B extends A { constructor(v) { super(v + 1); } f() { return super.f() + 10; } } new B(4).f()",
        "20",
    ),
    (
        "es6_class_static",
        "class MathUtil { static sq(n) { return n * n; } } MathUtil.sq(6)",
        "36",
    ),
    (
        "es6_instanceof",
        "class A {} class B extends A {} const b = new B(); String(b instanceof B) + ',' + String(b instanceof A)",
        "true,true",
    ),
    (
        "es6_object_create",
        "const p = { greet() { return 'hi:' + this.name; } }; const o = Object.create(p); o.name = 'bb'; o.greet()",
        "hi:bb",
    ),
    # Promises & async/await (use console.log so microtasks can resolve asynchronously)
    (
        "promise_chain",
        "Promise.resolve(2).then(x => x * 10).then(x => x + 5).then(x => console.log('P:' + x))",
        "P:25",
    ),
    (
        "promise_all",
        "Promise.all([Promise.resolve(1), Promise.resolve(2), Promise.resolve(3)]).then(xs => console.log(xs.join('-')))",
        "1-2-3",
    ),
    (
        "promise_race",
        "Promise.race([Promise.resolve('first'), Promise.resolve('second')]).then(x => console.log(x))",
        "first",
    ),
    (
        "async_await_try_catch",
        "async function f() { const a = await Promise.resolve(20); let b = 0; try { await Promise.reject(22); } catch (e) { b = e; } console.log(a + b); } f()",
        "42",
    ),
    # RegExp & String regex methods
    (
        "regex_literal_capture_i",
        "/foo-(\\d+)-([a-z]+)/i.exec('xx FOO-42-bar yy').slice(1).join(':')",
        "42:bar",
    ),
    (
        "regex_new_global_match",
        "'a1 b22 c333'.match(new RegExp('[a-z]\\\\d+', 'g')).join(',')",
        "a1,b22,c333",
    ),
    (
        "regex_multiline_flag",
        "'one\\ntwo\\nthree'.match(/^t\\w+/gm).join(',')",
        "two,three",
    ),
    (
        "regex_string_replace",
        "'cat bat mat'.replace(/[cb]at/g, 'X')",
        "X X mat",
    ),
    (
        "regex_string_split",
        "'a   b\\tc'.split(/\\s+/).join(',')",
        "a,b,c",
    ),
    # Map / Set / Error
    (
        "map_basic",
        "const m = new Map(); m.set('a', 10); m.set('b', 32); String(m.get('a') + m.get('b')) + ':' + String(m.has('a')) + ':' + m.size",
        "42:true:2",
    ),
    (
        "set_basic",
        "const s = new Set([1, 2, 2, 3]); s.add(4); s.delete(1); String(s.size) + ':' + String(s.has(3)) + ':' + String(s.has(1))",
        "3:true:false",
    ),
    (
        "error_object",
        "try { throw new TypeError('bad-arg'); } catch (e) { e.name + ':' + e.message + ':' + String(e instanceof Error) }",
        "TypeError:bad-arg:true",
    ),
]


def test_phase4():
    passed = 0
    failed = []
    for name, expr, expected in PHASE4_JS_VECTORS:
        res = run_lb(["--headless", "--eval-js", expr])
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if name.startswith(("promise_", "async_")):
            ok = res.returncode == 0 and expected in lines
            got = "|".join(lines)
        else:
            got = res.stdout.strip()
            ok = res.returncode == 0 and got == expected
        if ok:
            passed += 1
        else:
            failed.append((name, f"expected={expected!r} got={got!r} rc={res.returncode} err={res.stderr.strip()!r}"))

    # End-to-end HTML fixture check
    fx_res = run_lb(["--headless", "--dump-text", fixture_url("js_es6_async_regex.html")])
    fx_needles = [
        "ES6:Rex:sound:woof|animal|true|proto-ok",
        "REGEX:42:bar|a,b,c|X X mat",
        "COL:30|3|boom",
        "ASYNC:21|7|err",
    ]
    total = len(PHASE4_JS_VECTORS) + 1
    if fx_res.returncode == 0 and all(n in fx_res.stdout for n in fx_needles):
        passed += 1
    else:
        missing = [n for n in fx_needles if n not in fx_res.stdout]
        failed.append(("js_es6_async_regex_fixture", f"missing={missing!r} rc={fx_res.returncode} out={fx_res.stdout[:240]!r}"))

    return passed, total, failed


# ---------------------------------------------------------------------------
# Phase 4B Suite (Wave 2) — Generators, TypedArray, Proxy/Reflect, BigInt, Intl
# ---------------------------------------------------------------------------

PHASE4B_JS_VECTORS = [
    # Generators (yield, yield*, [...g], for..of, next() protocol)
    (
        "gen_yield_for_of",
        "function* count() { yield 10; yield 20; yield* [30, 40]; } let s = 0; for (const v of count()) { s += v; } s",
        "100",
    ),
    (
        "gen_yield_star_spread",
        "function* g() { yield 1; yield* [2, 3]; yield 4; } [...g()].join(',')",
        "1,2,3,4",
    ),
    (
        "gen_next_protocol",
        "function* g() { yield 'a'; yield 'b'; } const it = g(); const a = it.next(); const b = it.next(); const c = it.next(); a.value + ':' + a.done + '|' + b.value + ':' + b.done + '|' + c.done",
        "a:false|b:false|true",
    ),
    # TypedArray / ArrayBuffer
    (
        "typed_uint8_arraybuffer",
        "const buf = new ArrayBuffer(4); const u = new Uint8Array(buf); u[0] = 5; u[1] = 255; u[2] = 256; u[3] = 10; u[0] + ',' + u[1] + ',' + u[2] + ',' + u[3] + ':' + buf.byteLength",
        "5,255,0,10:4",
    ),
    (
        "typed_int32_array",
        "const a = new Int32Array([10, -20, 30]); a[0] + a[1] + a[2] + ':' + a.byteLength",
        "20:12",
    ),
    # Proxy + Reflect
    (
        "proxy_reflect_get",
        "const t = { a: 3, b: 4 }; const p = new Proxy(t, { get(o, k, r) { return Reflect.get(o, k, r) * 10; } }); p.a + p.b",
        "70",
    ),
    (
        "proxy_reflect_set",
        "const t = {}; const log = []; const p = new Proxy(t, { set(o, k, v, r) { log.push(k + '=' + v); return Reflect.set(o, k, v, r); } }); p.x = 42; t.x + ':' + log.join(',')",
        "42:x=42",
    ),
    # BigInt arbitrary precision
    (
        "bigint_add_precision",
        "String(123456789012345678901234567890n + 1n)",
        "123456789012345678901234567891",
    ),
    (
        "bigint_mul_sub",
        "String((1000000000000000000n * 3n) - 1n)",
        "2999999999999999999",
    ),
    # Intl.NumberFormat (decimal, currency, percent)
    (
        "intl_number_decimal",
        'new Intl.NumberFormat("en-US").format(1234567.89)',
        "1,234,567.89",
    ),
    (
        "intl_number_currency",
        'new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(1234.5)',
        "$1,234.50",
    ),
    (
        "intl_number_percent",
        'new Intl.NumberFormat("en-US", { style: "percent" }).format(0.256)',
        "26%",
    ),
    # Intl.Collator
    (
        "intl_collator_compare",
        'const c = new Intl.Collator("en"); [c.compare("a", "b"), c.compare("b", "a"), c.compare("a", "a")].join(",")',
        "-1,1,0",
    ),
]


def test_phase4b():
    passed = 0
    failed = []
    for name, expr, expected in PHASE4B_JS_VECTORS:
        res = run_lb(["--headless", "--eval-js", expr])
        got = res.stdout.strip()
        if res.returncode == 0 and got == expected:
            passed += 1
        else:
            failed.append((name, f"expected={expected!r} got={got!r} rc={res.returncode} err={res.stderr.strip()!r}"))

    fx_res = run_lb(["--headless", "--dump-text", fixture_url("js_wave2_features.html")])
    expected_out = (
        "GEN:100:10,20,30,40"
        "|U8:7,14,21,28:4"
        "|PROXY:42:42:x=42"
        "|BIG:123456789012345678901234567891"
        "|INTL:$1,234.50"
    )
    total = len(PHASE4B_JS_VECTORS) + 1
    if fx_res.returncode == 0 and expected_out in fx_res.stdout:
        passed += 1
    else:
        failed.append((
            "js_wave2_features_fixture",
            f"missing={expected_out!r} rc={fx_res.returncode} out={fx_res.stdout[:240]!r}",
        ))

    return passed, total, failed


# ---------------------------------------------------------------------------
# Phases 7–9 Lockstep: Wasm (+ upstream Ladybird wasm diff), DevTools, JIT, WebDriver/Sandbox
# ---------------------------------------------------------------------------

def _uleb128(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(b)
            return bytes(out)
        out.append(b | 0x80)


def _sleb128(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        sign = bool(b & 0x40)
        if (n == 0 and not sign) or (n == -1 and sign):
            out.append(b)
            return bytes(out)
        out.append(b | 0x80)


def _wasm_sec(sec_id, payload):
    return bytes([sec_id]) + _uleb128(len(payload)) + payload


def _wasm_name(s):
    b = s.encode("utf-8")
    return _uleb128(len(b)) + b


def _wasm_vec(items):
    return _uleb128(len(items)) + b"".join(items)


def _wasm_mod(types=(), funcs=(), tables=(), mems=(), globals_=(), exports=(), elems=(), codes=(), data=()):
    hdr = b"\x00asm\x01\x00\x00\x00"
    out = bytearray(hdr)
    if types:
        t_items = [b"\x60" + _wasm_vec([bytes([p]) for p in ps]) + _wasm_vec([bytes([r]) for r in rs]) for ps, rs in types]
        out += _wasm_sec(1, _wasm_vec(t_items))
    if funcs:
        out += _wasm_sec(3, _wasm_vec([_uleb128(ti) for ti in funcs]))
    if tables:
        out += _wasm_sec(4, _wasm_vec(list(tables)))
    if mems:
        out += _wasm_sec(5, _wasm_vec(list(mems)))
    if globals_:
        out += _wasm_sec(6, _wasm_vec(list(globals_)))
    if exports:
        e_items = [_wasm_name(nm) + bytes([kind]) + _uleb128(idx) for nm, kind, idx in exports]
        out += _wasm_sec(7, _wasm_vec(e_items))
    if elems:
        out += _wasm_sec(9, _wasm_vec(list(elems)))
    if codes:
        c_items = []
        for locals_, body in codes:
            loc_bytes = _wasm_vec([_uleb128(cnt) + bytes([vt]) for cnt, vt in locals_])
            full = loc_bytes + body + b"\x0b"
            c_items.append(_uleb128(len(full)) + full)
        out += _wasm_sec(10, _wasm_vec(c_items))
    if data:
        out += _wasm_sec(11, _wasm_vec(list(data)))
    return bytes(out)


def _f64_le(v):
    import struct
    return struct.pack("<d", v)


I32, I64, F32, F64 = 0x7F, 0x7E, 0x7D, 0x7C


def build_wasm_vectors():
    vectors = []
    # 1. i32.add(19, 23) -> 42
    vectors.append((
        "wasm_i32_add",
        _wasm_mod(
            types=[([I32, I32], [I32])],
            funcs=[0],
            exports=[("add", 0, 0)],
            codes=[([], bytes([0x20, 0x00, 0x20, 0x01, 0x6A]))],
        ),
        "add",
        [(I32, "19"), (I32, "23")],
        "42",
    ))
    # 2. (a * b - 7) / 3 with (10, 4) -> 11
    vectors.append((
        "wasm_i32_arith",
        _wasm_mod(
            types=[([I32, I32], [I32])],
            funcs=[0],
            exports=[("calc", 0, 0)],
            codes=[([], bytes([0x20, 0x00, 0x20, 0x01, 0x6C, 0x41, 0x07, 0x6B, 0x41, 0x03, 0x6D]))],
        ),
        "calc",
        [(I32, "10"), (I32, "4")],
        "11",
    ))
    # 3. recursive fib(10) -> 55
    fib_body = bytes([
        0x20, 0x00, 0x41, 0x02, 0x48,  # local.get 0; i32.const 2; i32.lt_s
        0x04, I32,                      # if (result i32)
        0x20, 0x00,                     #   local.get 0
        0x05,                           # else
        0x20, 0x00, 0x41, 0x01, 0x6B, 0x10, 0x00,  # fib(n-1)
        0x20, 0x00, 0x41, 0x02, 0x6B, 0x10, 0x00,  # fib(n-2)
        0x6A,                           # i32.add
        0x0B,                           # end
    ])
    vectors.append((
        "wasm_fib_10",
        _wasm_mod(
            types=[([I32], [I32])],
            funcs=[0],
            exports=[("fib", 0, 0)],
            codes=[([], fib_body)],
        ),
        "fib",
        [(I32, "10")],
        "55",
    ))
    # 4. loop sum(100) -> 5050
    sum_body = bytes([
        0x02, 0x40,                                # block (exit target for br_if 1)
        0x03, 0x40,                                # loop
        0x20, 0x00, 0x45, 0x0D, 0x01,              # if n == 0 br 1 (break block)
        0x20, 0x01, 0x20, 0x00, 0x6A, 0x21, 0x01,  # acc += n
        0x20, 0x00, 0x41, 0x01, 0x6B, 0x21, 0x00,  # n -= 1
        0x0C, 0x00,                                # br 0 (continue loop)
        0x0B,                                      # end loop
        0x0B,                                      # end block
        0x20, 0x01,                                # local.get acc
    ])
    vectors.append((
        "wasm_loop_sum_100",
        _wasm_mod(
            types=[([I32], [I32])],
            funcs=[0],
            exports=[("sum", 0, 0)],
            codes=[([(1, I32)], sum_body)],
        ),
        "sum",
        [(I32, "100")],
        "5050",
    ))
    # 5. i64 multiply + add (1000000, 1000000) -> 1000000000007
    vectors.append((
        "wasm_i64_mul_add",
        _wasm_mod(
            types=[([I64, I64], [I64])],
            funcs=[0],
            exports=[("muladd", 0, 0)],
            codes=[([], bytes([0x20, 0x00, 0x20, 0x01, 0x7E, 0x42, 0x07, 0x7C]))],
        ),
        "muladd",
        [(I64, "1000000"), (I64, "1000000")],
        "1000000000007",
    ))
    # 6. br_table dispatch: case 0 -> 100, case 1 -> 200, default -> 300
    br_body = (
        bytes([0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x20, 0x00, 0x0E, 0x02, 0x00, 0x01, 0x02, 0x0B, 0x41])
        + _sleb128(100)
        + bytes([0x0F, 0x0B, 0x41])
        + _sleb128(200)
        + bytes([0x0F, 0x0B, 0x41])
        + _sleb128(300)
    )
    vectors.append((
        "wasm_br_table_1",
        _wasm_mod(
            types=[([I32], [I32])],
            funcs=[0],
            exports=[("pick", 0, 0)],
            codes=[([], br_body)],
        ),
        "pick",
        [(I32, "1")],
        "200",
    ))
    # 7. linear memory store + load
    mem_body = bytes([
        0x41, 0x10, 0x20, 0x00, 0x36, 0x02, 0x00,  # i32.store addr=16 val=arg0
        0x41, 0x10, 0x28, 0x02, 0x00,              # i32.load addr=16
        0x41, 0x05, 0x6A,                          # + 5
    ])
    vectors.append((
        "wasm_memory_rw",
        _wasm_mod(
            types=[([I32], [I32])],
            funcs=[0],
            mems=[bytes([0x00, 0x01])],
            exports=[("memrw", 0, 0)],
            codes=[([], mem_body)],
        ),
        "memrw",
        [(I32, "37")],
        "42",
    ))
    # 8. mutable global get/set
    glob_body = bytes([
        0x23, 0x00, 0x20, 0x00, 0x6A, 0x24, 0x00,  # g = g + arg0
        0x23, 0x00,                                # return g
    ])
    vectors.append((
        "wasm_global_mut",
        _wasm_mod(
            types=[([I32], [I32])],
            funcs=[0],
            globals_=[bytes([I32, 0x01, 0x41, 0x0A, 0x0B])],  # mut i32 = 10
            exports=[("inc", 0, 0)],
            codes=[([], glob_body)],
        ),
        "inc",
        [(I32, "32")],
        "42",
    ))
    # 9. call_indirect via funcref table
    # func 0: double(x) = x * 2; func 1: dispatch(x) = call_indirect(x, 0)
    vectors.append((
        "wasm_call_indirect",
        _wasm_mod(
            types=[([I32], [I32])],
            funcs=[0, 0],
            tables=[bytes([0x70, 0x00, 0x01])],
            elems=[bytes([0x00, 0x41, 0x00, 0x0B, 0x01, 0x00])],
            exports=[("run", 0, 1)],
            codes=[
                ([], bytes([0x20, 0x00, 0x41, 0x02, 0x6C])),
                ([], bytes([0x20, 0x00, 0x41, 0x00, 0x11, 0x00, 0x00])),
            ],
        ),
        "run",
        [(I32, "21")],
        "42",
    ))
    # 10. f64 arithmetic: (x * 2.5) + 1.5 with 4.0 -> 11.5
    f64_body = (
        bytes([0x20, 0x00, 0x44]) + _f64_le(2.5) + bytes([0xA2, 0x44]) + _f64_le(1.5) + bytes([0xA0])
    )
    vectors.append((
        "wasm_f64_arith",
        _wasm_mod(
            types=[([F64], [F64])],
            funcs=[0],
            exports=[("fcalc", 0, 0)],
            codes=[([], f64_body)],
        ),
        "fcalc",
        [(F64, "4")],
        "11.5",
    ))
    return vectors


def discover_ladybird_wasm():
    env_bin = os.environ.get("LADYBIRD_WASM_BIN")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    p = shutil.which("wasm")
    if p and "ladybird" in p:
        return p
    for cand in sorted(glob.glob("/nix/store/*-ladybird-*/bin/wasm")):
        if os.path.isfile(cand):
            return cand
    return None


def _wasm_arg_prefix(vt):
    return {I32: "i32.const", I64: "i64.const", F32: "f32.const", F64: "f64.const"}[vt]


def _clean_wasm_num(s):
    s = s.strip()
    if s.startswith("->"):
        s = s[2:].strip()
    if s.endswith(".0"):
        return s[:-2]
    return s


def test_phase7(compare_ladybird=False, verbose=False):
    import tempfile
    passed = 0
    failed = []
    vectors = build_wasm_vectors()
    lb_wasm = discover_ladybird_wasm() if compare_ladybird else None
    lb_match = 0
    lb_diffs = []

    with tempfile.TemporaryDirectory(prefix="bb-wasm-") as td:
        for name, mod_bytes, func, wargs, expected in vectors:
            path = os.path.join(td, f"{name}.wasm")
            with open(path, "wb") as f:
                f.write(mod_bytes)
            bb_args = ["--run-wasm", path, "--func", func]
            for _, val in wargs:
                bb_args.extend(["--arg", val])
            res = run_lb(bb_args)
            got = res.stdout.strip()
            if res.returncode == 0 and _clean_wasm_num(got) == _clean_wasm_num(expected):
                passed += 1
            else:
                failed.append((name, f"expected={expected!r} got={got!r} rc={res.returncode} err={res.stderr.strip()!r}"))

            if lb_wasm:
                lb_cmd = [lb_wasm, "--instantiate", "--execute", func]
                for vt, val in wargs:
                    lb_cmd.extend(["--arg", f"{_wasm_arg_prefix(vt)}:{val}"])
                lb_cmd.append(path)
                lb_env = os.environ.copy()
                lb_env.pop("WAYLAND_DISPLAY", None)
                lb_env.pop("DISPLAY", None)
                lb_env["QT_QPA_PLATFORM"] = "offscreen"
                r_lb = subprocess.run(
                    lb_cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    env=lb_env,
                    timeout=15,
                )
                lb_out = r_lb.stdout.strip().splitlines()[-1].strip() if r_lb.stdout.strip() else ""
                if r_lb.returncode == 0 and _clean_wasm_num(got) == _clean_wasm_num(lb_out):
                    lb_match += 1
                    if verbose:
                        print(f"  WASM MATCH {name}: {got}")
                else:
                    lb_diffs.append((name, got, lb_out, r_lb.returncode, r_lb.stderr.strip()))

        # DevTools CDP checks
        html_path = os.path.join(td, "devtools.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write("<!doctype html><html><head><title>CDP Test</title></head><body><h1>Hello CDP</h1></body></html>")

        cdp_cases = [
            ("cdp_dom_get_document", '{"id":1,"method":"DOM.getDocument","params":{}}', '"root"'),
            ("cdp_runtime_eval", '{"id":2,"method":"Runtime.evaluate","params":{"expression":"21 * 2"}}', "42"),
            ("cdp_page_frame_tree", '{"id":3,"method":"Page.getFrameTree","params":{}}', '"frameTree"'),
        ]
        for cname, payload, needle in cdp_cases:
            res = run_lb(["--devtools-cdp", payload, "--html", html_path])
            if res.returncode == 0 and needle in res.stdout and '"error"' not in res.stdout:
                passed += 1
            else:
                failed.append((cname, f"missing={needle!r} rc={res.returncode} out={res.stdout.strip()!r} err={res.stderr.strip()!r}"))

    if compare_ladybird:
        print(f"[Ladybird Wasm diff] {lb_match}/{len(vectors)} exact matches (ref={lb_wasm or 'NOT FOUND'})")
        for name, got, lb_out, rc, err in lb_diffs:
            print(f"  DIFF {name}: bloodbird={got!r} ladybird={lb_out!r} (lb_rc={rc} err={err!r})")

    return passed, len(vectors) + 3, failed


def test_phase8():
    res = run_lb(["--jit-bench"])
    out = res.stdout.strip()
    checks = [
        ("jit_fib_20", "fib(20)=6765"),
        ("jit_sum_1000", "sum(1000)=500500"),
        ("jit_arith", "arith(17,25)=433"),
    ]
    passed = 0
    failed = []
    for name, needle in checks:
        if res.returncode == 0 and needle in out:
            passed += 1
        else:
            failed.append((name, f"missing={needle!r} rc={res.returncode} out={out!r} err={res.stderr.strip()!r}"))
    return passed, len(checks), failed


def test_phase9():
    passed = 0
    failed = []
    r_wd = run_lb(["--webdriver-smoke"])
    if r_wd.returncode == 0 and "WB" in r_wd.stdout and "42" in r_wd.stdout:
        passed += 1
    else:
        failed.append(("webdriver_smoke", f"rc={r_wd.returncode} out={r_wd.stdout.strip()!r} err={r_wd.stderr.strip()!r}"))

    r_sb = run_lb(["--sandbox-info"])
    if (
        r_sb.returncode == 0
        and "WebContent" in r_sb.stdout
        and "RequestServer" in r_sb.stdout
        and "ImageDecoder" in r_sb.stdout
    ):
        passed += 1
    else:
        failed.append(("sandbox_info", f"rc={r_sb.returncode} out={r_sb.stdout.strip()!r} err={r_sb.stderr.strip()!r}"))
    return passed, 2, failed


# ---------------------------------------------------------------------------
# Upstream Ladybird side-by-side comparison (--compare-ladybird)
# ---------------------------------------------------------------------------

def compare_with_ladybird(js_vectors, verbose=False):
    lb_bin, js_bin = discover_ladybird()
    print(f"[Ladybird ref]       Ladybird={lb_bin or 'NOT FOUND'} js={js_bin or 'NOT FOUND'}")
    if not lb_bin and not js_bin:
        print("  SKIP: no upstream Ladybird binary found (set LADYBIRD_BIN / LADYBIRD_JS_BIN)")
        return

    if js_bin:
        match = 0
        diffs = []
        for name, expr, expected in js_vectors:
            try:
                is_async = name.startswith(("promise_", "async_"))
                r_bb = run_lb(["--headless", "--eval-js", expr])
                r_lb = run_ladybird_js(js_bin, expr, print_last=not is_async)
                bb_out = r_bb.stdout.strip()
                lb_out = r_lb.stdout.strip().splitlines()[-1].strip() if r_lb.stdout.strip() else ""
                if bb_out == lb_out:
                    match += 1
                else:
                    diffs.append((name, bb_out, lb_out, r_lb.returncode))
            except subprocess.TimeoutExpired:
                diffs.append((name, "err", "timeout", -1))
        print(f"[Ladybird JS diff]   {match}/{len(js_vectors)} exact matches")
        for name, bb_out, lb_out, rc in diffs:
            print(f"  DIFF {name}: bloodbird={bb_out!r} ladybird={lb_out!r} (lb_rc={rc})")

    if lb_bin:
        fx_checks = [
            ("showcase.html", fixture_url("showcase.html")),
            ("html5_edge.html", fixture_url("html5_edge.html")),
            ("grid_calc_layers.html", fixture_url("grid_calc_layers.html")),
            ("js_es6_async_regex.html", fixture_url("js_es6_async_regex.html")),
            ("floats_tables_nth.html", fixture_url("floats_tables_nth.html")),
            ("js_wave2_features.html", fixture_url("js_wave2_features.html")),
        ]
        ok_count = 0
        for name, url in fx_checks:
            try:
                r_lb = run_ladybird_headless(lb_bin, "text", url, timeout=15)
                r_bb = run_lb(["--headless", "--dump-text", url], timeout=15)
                lb_norm = " ".join(r_lb.stdout.split())
                bb_norm = " ".join(r_bb.stdout.split())
                if r_lb.returncode == 0 and r_bb.returncode == 0 and lb_norm == bb_norm:
                    ok_count += 1
                    if verbose:
                        print(f"  MATCH {name}")
                else:
                    print(f"  DIFF {name}: bb_rc={r_bb.returncode} lb_rc={r_lb.returncode}")
                    if verbose:
                        print(f"    bloodbird: {bb_norm[:160]!r}")
                        print(f"    ladybird:  {lb_norm[:160]!r}")
            except subprocess.TimeoutExpired:
                print(f"  TIMEOUT {name} (ladybird headless)")
        print(f"[Ladybird text diff] {ok_count}/{len(fx_checks)} exact normalized matches")


def print_failures(failed, limit=25):
    for name, detail in failed[:limit]:
        print(f"  FAIL {name}: {detail}")
    if len(failed) > limit:
        print(f"  ... and {len(failed) - limit} more failures")


def main():
    parser = argparse.ArgumentParser(description="Bloodbird lockstep parity runner")
    parser.add_argument("--baseline-only", action="store_true", help="Run Phase 1 baseline suites only")
    parser.add_argument("--phases-2-4", action="store_true", help="Run Phase 2-4 suites only")
    parser.add_argument("--wave2", action="store_true", help="Run Wave 2 suites (Phase 3B & 4B) only")
    parser.add_argument("--phase", action="append", choices=["baseline", "2", "3", "4", "3b", "4b", "7", "8", "9"], help="Select specific phase(s)")
    parser.add_argument("--upstream-html-count", type=int, default=55, help="Expanded Phase 2 upstream HTML fixture count (default: 55)")
    parser.add_argument("--compare-ladybird", action="store_true", help="Compare outputs side-by-side against upstream headless Ladybird")
    parser.add_argument("--verbose", action="store_true", help="Verbose comparison output")
    args = parser.parse_args()

    if not os.path.isfile(BIN):
        print(f"ERROR: missing binary {BIN}", file=sys.stderr)
        return 2

    if args.phase:
        selected = set(args.phase)
    elif args.baseline_only:
        selected = {"baseline"}
    elif args.phases_2_4:
        selected = {"2", "3", "4"}
    elif args.wave2:
        selected = {"3b", "4b"}
    else:
        selected = {"baseline", "2", "3", "4", "3b", "4b", "7", "8", "9"}

    summary = []
    total_fail = 0
    js_vectors_for_cmp = []

    if "baseline" in selected:
        js_ok, js_tot, js_fail, base_vecs = test_js_vectors()
        js_vectors_for_cmp.extend(base_vecs)
        print(f"[LibJS lockstep]     {js_ok}/{js_tot} passed")
        print_failures(js_fail)
        summary.append(("Baseline LibJS", js_ok, js_tot))
        total_fail += len(js_fail)

        pg_ok, pg_tot, pg_fail = test_html_pages()
        print(f"[LibWeb pages]       {pg_ok}/{pg_tot} passed")
        print_failures(pg_fail)
        summary.append(("Baseline Pages", pg_ok, pg_tot))
        total_fail += len(pg_fail)

        up_ok, up_tot, up_fail = test_upstream_html_smoke(limit=25)
        print(f"[Upstream HTML DOM]  {up_ok}/{up_tot} upstream Tests/LibWeb/Text/input/HTML fixtures parsed cleanly")
        print_failures(up_fail)
        summary.append(("Baseline HTML25", up_ok, up_tot))
        total_fail += len(up_fail)

        url_cases = test_upstream_url_inventory()
        print(f"[Upstream TestURL]   {url_cases} TEST_CASE blocks tracked in upstream/ladybird/Tests/LibURL/TestURL.cpp")

    if "2" in selected:
        p2_ok, p2_tot, p2_fail, (u2_ok, u2_tot, u2_fail) = test_phase2(expanded_html_count=args.upstream_html_count)
        print(f"[Phase 2 HTML5/SVG]  {p2_ok}/{p2_tot} passed")
        print_failures(p2_fail)
        summary.append(("Phase 2 HTML5/SVG", p2_ok, p2_tot))
        total_fail += len(p2_fail)

        print(f"[Phase 2 HTML {u2_tot}]   {u2_ok}/{u2_tot} upstream Tests/LibWeb/Text/input/HTML fixtures parsed cleanly")
        print_failures(u2_fail)
        summary.append((f"Phase 2 HTML{u2_tot}", u2_ok, u2_tot))
        total_fail += len(u2_fail)

    if "3" in selected:
        p3_ok, p3_tot, p3_fail = test_phase3()
        print(f"[Phase 3 CSS/Layout] {p3_ok}/{p3_tot} passed")
        print_failures(p3_fail)
        summary.append(("Phase 3 CSS/Layout", p3_ok, p3_tot))
        total_fail += len(p3_fail)

    if "4" in selected:
        js_vectors_for_cmp.extend(PHASE4_JS_VECTORS)
        p4_ok, p4_tot, p4_fail = test_phase4()
        print(f"[Phase 4 JS/Async]   {p4_ok}/{p4_tot} passed")
        print_failures(p4_fail)
        summary.append(("Phase 4 JS/Async", p4_ok, p4_tot))
        total_fail += len(p4_fail)

    if "3b" in selected:
        p3b_ok, p3b_tot, p3b_fail = test_phase3b()
        print(f"[Phase 3B Wave2]     {p3b_ok}/{p3b_tot} passed")
        print_failures(p3b_fail)
        summary.append(("Phase 3B Wave2", p3b_ok, p3b_tot))
        total_fail += len(p3b_fail)

    if "4b" in selected:
        js_vectors_for_cmp.extend(PHASE4B_JS_VECTORS)
        p4b_ok, p4b_tot, p4b_fail = test_phase4b()
        print(f"[Phase 4B Wave2]     {p4b_ok}/{p4b_tot} passed")
        print_failures(p4b_fail)
        summary.append(("Phase 4B Wave2", p4b_ok, p4b_tot))
        total_fail += len(p4b_fail)

    if "7" in selected:
        p7_ok, p7_tot, p7_fail = test_phase7(compare_ladybird=args.compare_ladybird, verbose=args.verbose)
        print(f"[Phase 7 Wasm/CDP]   {p7_ok}/{p7_tot} passed")
        print_failures(p7_fail)
        summary.append(("Phase 7 Wasm/CDP", p7_ok, p7_tot))
        total_fail += len(p7_fail)

    if "8" in selected:
        p8_ok, p8_tot, p8_fail = test_phase8()
        print(f"[Phase 8 x64 JIT]    {p8_ok}/{p8_tot} passed")
        print_failures(p8_fail)
        summary.append(("Phase 8 x64 JIT", p8_ok, p8_tot))
        total_fail += len(p8_fail)

    if "9" in selected:
        p9_ok, p9_tot, p9_fail = test_phase9()
        print(f"[Phase 9 WD/Sandbox] {p9_ok}/{p9_tot} passed")
        print_failures(p9_fail)
        summary.append(("Phase 9 WD/Sandbox", p9_ok, p9_tot))
        total_fail += len(p9_fail)

    if args.compare_ladybird:
        if not js_vectors_for_cmp:
            js_vectors_for_cmp = list(PHASE4_JS_VECTORS) + list(PHASE4B_JS_VECTORS)
        compare_with_ladybird(js_vectors_for_cmp, verbose=args.verbose)

    if len(summary) > 1 or not args.baseline_only:
        print("\n--- Summary ---")
        grand_ok = sum(ok for _, ok, _ in summary)
        grand_tot = sum(tot for _, _, tot in summary)
        for label, ok, tot in summary:
            status = "PASS" if ok == tot else "FAIL"
            pct = (100.0 * ok / tot) if tot else 0.0
            print(f"  {status:4s}  {label:22s} {ok:3d}/{tot:<3d} ({pct:5.1f}%)")
        grand_pct = (100.0 * grand_ok / grand_tot) if grand_tot else 0.0
        print(f"  TOTAL {'':22s} {grand_ok:3d}/{grand_tot:<3d} ({grand_pct:5.1f}%)")

    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
