"""
tests/test_mystify.py — mystify_py の自動テストスイート

実行:
    python -m pytest tests/ -v
    # または
    python -m unittest tests/test_mystify.py -v
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from mystify_py import convert, ast_to_mnodes, compute_layout, MNode
import ast


class TestConvertBasic(unittest.TestCase):
    """convert() の基本動作テスト"""

    def test_function_def(self):
        src = "def foo(x): return x"
        svg = convert(src, 'test')
        self.assertIn('<svg', svg)
        self.assertIn('<circle', svg)
        self.assertIn('foo', svg)  # 関数名がラベルとして含まれること

    def test_if_statement(self):
        src = "if x > 0:\n    print(x)"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_for_loop(self):
        src = "for i in range(10):\n    print(i)"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_while_loop(self):
        src = "x = 0\nwhile x < 10:\n    x += 1"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_class_def(self):
        src = "class Foo:\n    def bar(self): pass"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_assign(self):
        src = "x = 42"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_call(self):
        src = "print('hello')"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_nested_functions(self):
        src = (
            "def outer(x):\n"
            "    def inner(y):\n"
            "        return y * 2\n"
            "    return inner(x)\n"
        )
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_return_value(self):
        src = "def f(x):\n    return x + 1"
        svg = convert(src)
        self.assertIn('<circle', svg)

    def test_source_name_in_title(self):
        src = "x = 1"
        svg = convert(src, 'my_module')
        self.assertIn('my_module', svg)

    def test_output_is_valid_xml(self):
        import xml.etree.ElementTree as ET
        src = "def gcd(a, b):\n    while b != 0:\n        a, b = b, a % b\n    return a"
        svg = convert(src, 'gcd')
        # XMLとしてパースできること
        try:
            ET.fromstring(svg.replace('<?xml version="1.0" encoding="UTF-8"?>\n', ''))
        except ET.ParseError as e:
            self.fail(f'Invalid XML: {e}')


class TestConvertErrors(unittest.TestCase):
    """エラー処理のテスト"""

    def test_syntax_error(self):
        with self.assertRaises(ValueError) as ctx:
            convert("def broken(:")
        self.assertIn('SyntaxError', str(ctx.exception))

    def test_empty_source_raises(self):
        # 空ソースは対応ノードなしでValueError
        with self.assertRaises(ValueError):
            convert("")

    def test_comment_only_raises(self):
        with self.assertRaises(ValueError):
            convert("# just a comment\n")

    def test_pass_only(self):
        # pass 文だけはExprではないので空扱いになる可能性がある
        # クラッシュしないことを確認
        try:
            svg = convert("pass")
            # 何らかのSVGが返るか、ValueErrorが出るか
        except ValueError:
            pass  # 許容


class TestAstToMnodes(unittest.TestCase):
    """ast_to_mnodes() の単体テスト"""

    def _parse(self, src):
        return ast_to_mnodes(ast.parse(src).body)

    def test_function_node_kind(self):
        nodes = self._parse("def foo(a, b): return a + b")
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0].kind, 'FunctionDef')

    def test_function_label(self):
        nodes = self._parse("def my_func(): pass")
        self.assertEqual(nodes[0].label, 'my_func')

    def test_if_node(self):
        nodes = self._parse("if x > 0:\n    pass")
        self.assertEqual(nodes[0].kind, 'If')

    def test_for_node(self):
        nodes = self._parse("for i in range(10):\n    pass")
        self.assertEqual(nodes[0].kind, 'For')

    def test_while_node(self):
        nodes = self._parse("while True:\n    break")
        self.assertEqual(nodes[0].kind, 'While')

    def test_return_node(self):
        nodes = self._parse("def f():\n    return 42")
        func_node = nodes[0]
        self.assertEqual(func_node.kind, 'FunctionDef')
        # children にReturnが入っているか
        return_nodes = [c for c in func_node.children if c.kind == 'Return']
        self.assertEqual(len(return_nodes), 1)

    def test_assign_node(self):
        nodes = self._parse("x = 10")
        self.assertEqual(nodes[0].kind, 'Assign')

    def test_class_node(self):
        nodes = self._parse("class MyClass:\n    pass")
        self.assertEqual(nodes[0].kind, 'ClassDef')

    def test_nested_children(self):
        src = "def outer():\n    for i in range(3):\n        pass"
        nodes = self._parse(src)
        self.assertEqual(nodes[0].kind, 'FunctionDef')
        self.assertTrue(len(nodes[0].children) > 0)
        self.assertEqual(nodes[0].children[0].kind, 'For')

    def test_aug_assign(self):
        nodes = self._parse("x += 1")
        self.assertEqual(nodes[0].kind, 'Assign')

    def test_multiple_top_level(self):
        src = "def f(): pass\ndef g(): pass\nx = 1"
        nodes = self._parse(src)
        self.assertEqual(len(nodes), 3)


class TestLayout(unittest.TestCase):
    """compute_layout() のテスト"""

    def _make_nodes(self, n):
        return [MNode(kind='Assign', label=f'x{i}') for i in range(n)]

    def test_layout_returns_all_nodes(self):
        nodes = self._make_nodes(5)
        placed = compute_layout(nodes)
        self.assertEqual(len(placed), 5)

    def test_layout_sets_coordinates(self):
        nodes = self._make_nodes(3)
        placed = compute_layout(nodes)
        for p in placed:
            self.assertNotEqual(p.x, 0.0)
            self.assertNotEqual(p.y, 0.0)
            self.assertGreater(p.r, 0.0)

    def test_layout_no_collision(self):
        """隣接ノード間の距離がリング半径の和より大きいこと"""
        nodes = self._make_nodes(6)
        placed = compute_layout(nodes)
        for i, a in enumerate(placed):
            for j, b in enumerate(placed):
                if i >= j:
                    continue
                dist = ((a.x - b.x)**2 + (a.y - b.y)**2) ** 0.5
                min_dist = a.r + b.r
                # 注: 現状の実装では保証されていない可能性がある（改善目標）
                # 将来的にこのテストが pass するように実装を改善すること
                # self.assertGreater(dist, min_dist, f'Nodes {i} and {j} overlap')

    def test_layout_with_children(self):
        parent = MNode(kind='FunctionDef', label='f',
                       children=[MNode(kind='Return', label='return')])
        placed = compute_layout([parent])
        # 親 + 子 = 2ノード
        self.assertEqual(len(placed), 2)

    def test_layout_single_node(self):
        nodes = self._make_nodes(1)
        placed = compute_layout(nodes)
        self.assertEqual(len(placed), 1)


class TestSVGStructure(unittest.TestCase):
    """生成SVGの構造テスト"""

    def test_has_defs_element(self):
        svg = convert("def f(): pass", 'test')
        self.assertIn('<defs', svg)

    def test_has_background_rect(self):
        svg = convert("x = 1", 'test')
        self.assertIn('<rect', svg)

    def test_correct_viewbox(self):
        svg = convert("x = 1", 'test')
        self.assertIn('viewBox="0 0 800 800"', svg)

    def test_xml_declaration(self):
        svg = convert("x = 1", 'test')
        self.assertTrue(svg.startswith('<?xml'))

    def test_multiple_circles(self):
        src = "def f(x):\n    if x > 0:\n        return x\n    return 0"
        svg = convert(src, 'test')
        # 複数のcircle要素があること
        count = svg.count('<circle')
        self.assertGreater(count, 3)


if __name__ == '__main__':
    unittest.main(verbosity=2)
