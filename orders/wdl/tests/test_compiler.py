"""Run from ~/ai-system:   python3 -m unittest orders.wdl.tests.test_compiler -v"""
import html
import re
import unittest
from pathlib import Path

from orders.wdl.compiler import compile_wdl, compile_wdl_ex, parse_elements
from orders.wdl.skill_tool import wdl_to_page

FIX = Path(__file__).parent / "fixtures"


def fixture(name):
    return (FIX / f"{name}.wdl").read_text(encoding="utf-8")


def codes(src, level=None):
    return [d.code for d in compile_wdl_ex(src).diagnostics if level in (None, d.level)]


def rule(css, selector):
    m = re.search(re.escape(selector) + r"\{ ([^}]*) \}", css)
    return dict(x.split(":", 1) for x in m.group(1).split("; ") if x) if m else {}


class Fixtures(unittest.TestCase):
    """The three programs from the project handoff must stay clean."""

    def test_no_errors_or_warnings(self):
        for name in ("small", "medium", "novacloud"):
            r = compile_wdl_ex(fixture(name))
            self.assertEqual([d.format() for d in r.diagnostics if d.level != "info"], [], name)

    def test_novacloud_structure(self):
        els = parse_elements(fixture("novacloud"))
        self.assertEqual([e.code for e in els], ["NV", "RW", "RW", "RW", "RW", "MD", "MD"])
        self.assertEqual(len(els[2].children), 4)  # KPI strip

    def test_three_cards_stay_three(self):
        h, _ = compile_wdl(fixture("medium"))
        self.assertEqual(h.count('class="cd1 '), 3)

    def test_card_rows_become_even_grids(self):
        _, css = compile_wdl(fixture("novacloud"))
        self.assertEqual(rule(css, ".kpi_strip")["display"], "grid")
        self.assertIn("auto-fit", rule(css, ".kpi_strip")["grid-template-columns"])
        self.assertEqual(rule(css, ".kpi_strip")["align-items"], "stretch")
        # a lone card keeps the plain flex row
        self.assertEqual(rule(css, ".hero")["display"], "flex")

    def test_mixed_row_cards_share_space(self):
        _, css = compile_wdl('RW#r [ TX3="t" CD1 [ TX3="a" ] CD1 [ TX3="b" ] ]')
        self.assertEqual(rule(css, ".r")["display"], "flex")
        self.assertEqual(rule(css, ".cd1_3")["flex"], "1 1 240px")

    def test_explicit_width_opts_out(self):
        _, css = compile_wdl('RW#r [ CD1 {w, , , w=300} CD1 {w, , , w=300} ]')
        self.assertEqual(rule(css, ".r")["display"], "flex")


class Defaults(unittest.TestCase):
    def test_button_defaults_and_hover(self):
        _, css = compile_wdl('BT1#b="Go" {bl, 2, , wT bl80H}')
        r = rule(css, ".b")
        self.assertEqual(r["background"], "#2563EB")
        self.assertEqual(r["color"], "#FFFFFF")
        self.assertEqual(r["height"], "40px")
        self.assertIn("#", rule(css, ".b:hover")["background"])

    def test_positions(self):
        _, css = compile_wdl('SH3#a="x" {bl, 2, cu30}\nSH3#b="y" {bl, 2, c}')
        a, b = rule(css, ".a"), rule(css, ".b")
        self.assertEqual((a["left"], a["top"], a["transform"]), ("50%", "30%", "translateX(-50%)"))
        self.assertEqual(b["transform"], "translate(-50%, -50%)")

    def test_scales(self):
        _, css = compile_wdl('TX2#t="x" {gy90, , , ts=4 tw=b pad=3 g=24 e=1:12}')
        r = rule(css, ".t")
        self.assertEqual((r["font-size"], r["font-weight"], r["padding"], r["gap"], r["border-radius"]),
                         ("32px", "700", "16px", "24px", "12px"))

    def test_multi_value_padding_and_corners(self):
        _, css = compile_wdl('CD1#c {w, , , pad=8/16 e=1:16/1:16/0/0}')
        r = rule(css, ".c")
        self.assertEqual(r["padding"], "8px 16px")
        self.assertEqual(r["border-radius"], "16px 16px 0 0")

    def test_justify_and_align(self):
        _, css = compile_wdl('NV#n {gy90, , , just=end alin=start}')
        r = rule(css, ".n")
        self.assertEqual((r["justify-content"], r["align-items"]), ("flex-end", "flex-start"))


class Syntax(unittest.TestCase):
    def test_single_line_children_and_comments(self):
        src = 'RW#a [ TX3="one" TX3="two" ] // trailing\n/* block\ncomment */ BT1="x"'
        els = parse_elements(src)
        self.assertEqual([e.code for e in els], ["RW", "BT"])
        self.assertEqual([c.content for c in els[0].children], ["one", "two"])

    def test_suffix_order_is_free(self):
        a = parse_elements('BT1#b="x" {bl} !c{alert:hi} ->page.x')[0]
        b = parse_elements('BT1 ->page.x !c{alert:hi} {bl} ="x" #b')[0]
        self.assertEqual((a.name, a.content, a.link, a.event), (b.name, b.content, b.link, b.event))

    def test_event_text_may_contain_punctuation(self):
        el = parse_elements('BT1="x" !c{alert:Status: READY! (ok)}')[0]
        self.assertEqual(el.event, "alert:Status: READY! (ok)")

    def test_loops(self):
        h, _ = compile_wdl('CD1*3g3 [ TX3="a" ]')
        self.assertEqual(h.count('class="cd1 '), 3)
        self.assertIn("repeat(3,1fr)", h)

    def test_external_links_are_safe(self):
        h, _ = compile_wdl('BT1="x" ->url:https://example.com')
        self.assertIn('rel="noopener noreferrer"', h)
        self.assertIn('target="_blank"', h)


class Safety(unittest.TestCase):
    def test_content_is_escaped(self):
        h, _ = compile_wdl('TX3="<script>alert(1)</script> & co"')
        self.assertNotIn("<script>", h)
        self.assertIn("&amp; co", h)

    def test_event_text_cannot_break_out(self):
        h, _ = compile_wdl("""BT1="x" !c{alert:it's "quoted" </button>}""")
        onclick = re.search(r' onclick="([^"]*)"', h).group(1)
        self.assertEqual(html.unescape(onclick), 'alert("it\'s \\"quoted\\" </button>")')

    def test_javascript_urls_rejected(self):
        self.assertIn("E207", codes('BT1="x" ->url:javascript:alert(1)', "error"))


class Errors(unittest.TestCase):
    def err(self, src, code):
        r = compile_wdl_ex(src)
        hits = [d for d in r.errors if d.code == code]
        self.assertTrue(hits, f"{code} not reported; got {[d.format() for d in r.diagnostics]}")
        return hits[0]

    def test_unknown_component_has_position_and_hint(self):
        d = self.err('RW [\n  BTT="x"\n]', "E101")
        self.assertEqual((d.line, d.col), (2, 3))
        self.assertIn('"BT"', d.hint)

    def test_spec_component_not_implemented_yet(self):
        d = self.err('HR1="x"', "E101")
        self.assertIn("not implemented", d.message)

    def test_unclosed_bracket_points_at_opener(self):
        d = self.err('RW#a {gy10} [\n  TX3="x"\n', "E102")
        self.assertEqual((d.line, d.col), (1, 13))

    def test_unmatched_closer(self):
        d = self.err('TX3="x"\n]\n', "E103")
        self.assertEqual(d.line, 2)

    def test_unterminated_string_does_not_swallow_next_line(self):
        r = compile_wdl_ex('TX3="oops\nBT1="ok"')
        self.assertIn("E104", [d.code for d in r.errors])
        self.assertIn('class="bt1 ', r.html)

    def test_unclosed_brace(self):
        self.err('BT1="x" {bl, 2\nTX3="y"', "E105")

    def test_duplicate_name(self):
        d = self.err('BT1#a="x"\nBT1#a="y"', "E202")
        self.assertEqual(d.line, 2)

    def test_unknown_modal_target_with_suggestion(self):
        d = self.err('BT1="x" !c{open:logn}\nMD1#login {w}', "E201")
        self.assertIn("#login", d.hint)

    def test_target_must_be_modal(self):
        self.err('TX3#t="x"\nBT1="x" !c{open:t}', "E203")

    def test_open_needs_target(self):
        self.err('BT1="x" !c{open:}', "E205")

    def test_bad_loop_count(self):
        self.err("CD1*0", "E109")

    def test_one_bad_line_does_not_hide_the_rest(self):
        r = compile_wdl_ex('BTT="x"\nTX3="still here"\nBT1="and me"')
        self.assertIn("still here", r.html)
        self.assertIn("and me", r.html)


class Warnings(unittest.TestCase):
    def test_unknown_key_and_value(self):
        c = codes('TX3="x" {gy90, , , tz=3 ts=abc}', "warning")
        self.assertEqual(sorted(c), ["W501", "W504"])

    def test_unknown_color(self):
        self.assertIn("W501", codes('CD1 {zz99}', "warning"))

    def test_named_key_in_positional_slot(self):
        r = compile_wdl_ex('CD1#c {pad=16}')
        self.assertEqual([d.code for d in r.warnings], ["W503"])
        self.assertEqual(rule(r.css, ".c")["padding"], "16px")  # still applied

    def test_color_without_target(self):
        self.assertIn("W501", codes('BT1="x" {bl, , , wT bl80}', "warning"))

    def test_unimplemented_event(self):
        self.assertIn("W505", codes('BT1="x" !h{alert:hi}', "warning"))

    def test_modal_without_name(self):
        self.assertIn("W510", codes('MD1 {w}', "warning"))

    def test_image_needs_alt(self):
        self.assertIn("W508", codes('IM1="a.png"', "warning"))
        self.assertEqual(codes('IM1="a.png" {w, , , alt="A photo"}', "warning"), [])

    def test_column_points_into_the_slot(self):
        d = compile_wdl_ex('BT1="x" {bl, 2, , zz=1}').warnings[0]
        self.assertEqual((d.line, d.col), (1, 19))


class Page(unittest.TestCase):
    def test_page_wrapper(self):
        page = wdl_to_page('TX1="Hi"', title="A <b> title")
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("A &lt;b&gt; title", page)

    def test_empty_source(self):
        r = compile_wdl_ex("")
        self.assertEqual((r.html, r.diagnostics), ("", []))


class M15Fixes(unittest.TestCase):
    def test_named_loop_warns(self):
        self.assertIn("W512", codes('BT1#b*3="x"', "warning"))

    def test_focus_visible_not_repeated_per_element(self):
        _, css = compile_wdl('RW [ TX3="a" TX3="b" BT1="c" ]')
        self.assertEqual(css.count(":focus-visible"), 0)

    def test_modal_has_aria_dialog(self):
        h, _ = compile_wdl('MD1#m {w} [ TX3="hi" ]')
        self.assertIn('role="dialog"', h)
        self.assertIn('aria-modal="true"', h)


class M2Registry(unittest.TestCase):
    def test_registry_exports_all_tags(self):
        from orders.wdl.registry import COMPONENTS, get_component
        self.assertIn("BT", COMPONENTS)
        self.assertEqual(get_component("NV").tag, "nav")
        self.assertTrue(get_component("IM").requires_alt)

    def test_dark_card_adapts_border_color(self):
        _, css = compile_wdl('CD1#dark {gy90, , , pad=16}')
        self.assertIn("rgba(255,255,255,0.16)", rule(css, ".dark").get("border-color", ""))


    def test_semantic_module_importable(self):
        from orders.wdl.semantic import check_references, check_link_scheme
        self.assertTrue(callable(check_references))
        self.assertTrue(callable(check_link_scheme))


class M3Runtime(unittest.TestCase):
    def test_runtime_module_exports_js(self):
        from orders.wdl.runtime import RUNTIME_JS, STATE_ACTIONS
        self.assertIn("__yzed", RUNTIME_JS)
        self.assertIn("inc", STATE_ACTIONS)

    def test_state_actions_compile_without_warnings(self):
        r = compile_wdl_ex('BT1="+1" !c{inc:cart}\nBT1="Reset" !c{set:cart=0}\nBT1="Tog" !c{toggle:panel}')
        self.assertEqual([d.format() for d in r.diagnostics if d.level != "info"], [])
        self.assertIn("window.__yzed.inc", r.html)
        self.assertIn("window.__yzed.set", r.html)
        self.assertIn("window.__yzed.toggle", r.html)


    def test_bind_attr_and_auto_runtime_injection(self):
        src = 'TX3="0" {gy90, , , bind=cart}\nBT1="+" !c{inc:cart}'
        page = wdl_to_page(src)
        self.assertIn('data-bind="cart"', page)
        self.assertIn("<script>(function(){", page)
        static_page = wdl_to_page('TX3="Hello"')
        self.assertNotIn("__YZED_STATE__", static_page)


class M4Backend(unittest.TestCase):
    def test_seed_add_edit_query_and_validation(self):
        from orders.wdl.backend import SQLiteAdapter
        db = SQLiteAdapter(":memory:")
        db.register_table("items", {"name": "str", "price": "int", "active": "bool"})
        self.assertEqual(db.seed("items", [{"name": "A", "price": 10, "active": True}]), 1)
        self.assertEqual(db.seed("items", [{"name": "B", "price": 20, "active": True}]), 0)
        rid = db.add("items", {"name": "C", "price": 30, "active": False})
        db.edit("items", rid, {"price": 35})
        rows = db.query("items", {"name": "C"})
        self.assertEqual(rows[0]["price"], 35)
        with self.assertRaises(TypeError):
            db.add("items", {"name": "Bad", "price": "free", "active": True})
        db.close()

    def test_tx_rolls_back_on_error(self):
        from orders.wdl.backend import SQLiteAdapter
        db = SQLiteAdapter(":memory:")
        db.register_table("items", {"name": "str", "price": "int"})
        with self.assertRaises(ValueError):
            db.tx([
                ("add", "items", ({"name": "Valid", "price": 5},)),
                ("add", "items", ({"name": "Invalid", "unknown_field": 1},)),
            ])
        self.assertEqual(db.query("items"), [])
        db.close()


    def test_database_bridge_protocol_contract(self):
        from orders.wdl.backend import DatabaseBridge, SQLiteAdapter
        for method in ("query", "add", "edit", "tx"):
            self.assertTrue(hasattr(DatabaseBridge, method))
            self.assertTrue(callable(getattr(SQLiteAdapter, method)))


class M5FormatterAndDX(unittest.TestCase):
    def test_format_wdl_indents_nested_blocks(self):
        from orders.wdl.formatter import format_wdl
        messy = 'RW#main [\nTX3="Hi"\nCO [\nBT1="Ok"\n]\n]'
        formatted = format_wdl(messy)
        self.assertEqual(
            formatted,
            'RW#main [\n  TX3="Hi"\n  CO [\n    BT1="Ok"\n  ]\n]\n',
        )

    def test_get_completions_uses_registry(self):
        from orders.wdl.formatter import get_completions
        c = get_completions()
        self.assertIn("BT", c["components"])
        self.assertIn("inc", c["actions"])
        self.assertIn("bind", c["keys"])


class M6ProductionReady(unittest.TestCase):
    def test_http_bridge_implements_contract(self):
        from orders.wdl.backend import DatabaseBridge, HttpBridge
        for method in ("query", "add", "edit", "tx"):
            self.assertTrue(hasattr(DatabaseBridge, method))
            self.assertTrue(callable(getattr(HttpBridge, method)))

    def test_studio_format_and_completions_routes(self):
        import orders.wdl.wdl_server as ws
        res_fmt = ws.format_code(ws.CompileReq(code='RW [\nTX3="Hi"\n]'))
        self.assertEqual(res_fmt["code"], 'RW [\n  TX3="Hi"\n]\n')
        res_cmp = ws.completions()
        self.assertIn("BT", res_cmp["components"])
        self.assertIn("inc", res_cmp["actions"])


class M7CLIExport(unittest.TestCase):
    def test_cli_export_and_format(self):
        import tempfile
        from orders.wdl.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "app.wdl"
            out = Path(tmp) / "dist" / "index.html"
            src.write_text('RW [\nTX3="Hello YZED"\n]', encoding="utf-8")
            self.assertEqual(main([str(src), "--format"]), 0)
            self.assertIn('  TX3="Hello YZED"', src.read_text(encoding="utf-8"))
            self.assertEqual(main([str(src), "-o", str(out)]), 0)
            self.assertTrue(out.exists())
            self.assertIn("Hello YZED", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
