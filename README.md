# mystify_py

**Python AST → Mystical-style SVG magical circle**  
Python ソースコードを AST 解析し、魔法陣風 SVG に変換するツール。

```
python3 src/mystify_py.py examples/fibonacci.py --show
```

![fibonacci magical circle](examples/fibonacci_mystical.svg)

---

## About / 概要

`mystify_py` takes any Python source file and renders it as a **magical circle**
in the style of the [Mystical programming language](https://suberic.net/~dmm/projects/mystical/README.html)
by Denis Moskowitz.

Each statement in the AST becomes a **ring** with a unique sigil.
The nesting structure (functions, classes, control flow) maps to
concentric ring hierarchies, making the logical shape of a program visible
as a piece of arcane geometry.

**Mystical との関係**  
Mystical は PostScript ベースのスタック型難解言語で、命令をリング・シジル・リムテキストで表現します。
`mystify_py` はその視覚言語を Python の AST 構造に適用した独立実装です。
Mystical 本家コードを含まず、SVG を標準ライブラリのみで生成します。

---

## Requirements / 必要環境

- Python 3.8+
- **Standard library only** — zero external dependencies / 依存ゼロ

```
ast  math  xml.etree.ElementTree  pathlib  argparse
```

No `pip install` needed.

---

## Usage / 使い方

### Basic / 基本

```bash
# Output to <input>_mystical.svg
python3 src/mystify_py.py examples/gcd.py

# Specify output path
python3 src/mystify_py.py examples/gcd.py -o output/magic.svg

# Open in browser immediately
python3 src/mystify_py.py examples/gcd.py --show

# Read from stdin
echo "def f(x): return x * 2" | python3 src/mystify_py.py -

# Pipe a file
cat my_module.py | python3 src/mystify_py.py - -o my_module_mystical.svg
```

### Options

| Option | Description |
|--------|-------------|
| `input` | Python file path, or `-` for stdin |
| `-o PATH` | Output SVG path (default: `<input>_mystical.svg`) |
| `--show` | Open generated SVG in the default browser |

---

## Sigil Reference / シジル対応表

Each AST node type is rendered with a distinct sigil and color.

| AST Node | Kind | Sigil | Color |
|----------|------|-------|-------|
| `def` / `async def` | `FunctionDef` | Hexagram (六芒星) + center dot | `#c8a96e` |
| `class` | `ClassDef` | Octagram (八芒星) + inner circle | `#dbbe88` |
| `if` | `If` | Triangle + fork lines (三角＋分岐) | `#e8a84e` |
| `for` / `async for` | `For` | Spiral (スパイラル) | `#4ecdc4` |
| `while` | `While` | Spiral + inner ring (スパイラル＋内円) | `#3ab8b0` |
| `return` | `Return` | Arrow (矢印) | `#e05c5c` |
| `=` / `+=` | `Assign` | Equal sign (＝) | `#a0c8a0` |
| Function call | `Call` | Concentric circles (同心円) | `#c0a0e0` |
| `with` | `With` | Bracket pair (括弧) | `#80b0d0` |
| `try` / `except` | `Try` | Shield (盾形) | `#d080a0` |
| `import` / `from` | `Assign`* | Equal sign | `#a0c8a0` |
| `lambda` | `Lambda` | Lightning bolt (稲妻) | `#f0c040` |
| `[… for …]` `{…}` `(…)` | `Comprehension` | Double hexagon + convergence arrows (二重六角形) | `#60c8f0` |

\* `import` statements map to the `Assign` kind (binding semantics).

**Reading the rim text / リムテキスト**  
Each ring carries a short description of the statement flowing around its inner rim —
function signatures, conditions, loop targets, etc.

---

## Project Layout / ディレクトリ構成

```
mystical_project/
├── README.md
├── CLAUDE.md                   ← agent instructions & known issues
├── src/
│   └── mystify_py.py           ← single-file implementation (~650 lines)
├── tests/
│   └── test_mystify.py         ← 36 unit tests
├── examples/
│   ├── gcd.py                  ← Euclidean GCD + LCM
│   ├── fibonacci.py            ← Fibonacci class with memoization
│   └── fibonacci_mystical.svg  ← sample output
└── .claude/
    └── agents/                 ← sub-agent definitions for Claude Code
        ├── architect.md
        ├── designer.md
        ├── evaluator.md
        └── refactor.md
```

---

## Running Tests / テスト実行

```bash
cd mystical_project

# Using unittest (built-in)
python3 -m unittest tests/test_mystify.py -v

# Using pytest (if installed)
python3 -m pytest tests/ -v
```

**36 tests** covering:

- `TestConvertBasic` — SVG output for all major statement types
- `TestConvertErrors` — syntax errors, empty files, edge cases
- `TestAstToMnodes` — AST → MNode mapping unit tests
- `TestLayout` — coordinate calculation, radius, node count
- `TestSVGStructure` — XML validity, viewBox, required elements

---

## Development History / 開発履歴

| Version | Changes |
|---------|---------|
| **v1.0** | Initial implementation. AST → MNode → SVG pipeline. Sigils for FunctionDef, ClassDef, If, For, While, Return, Assign, Call, With, Try. |
| **v1.1** | Added `ast.Import` / `ast.ImportFrom` support. Resolved `ValueError` on import-only files. |
| **v1.2** | Rewrote collision detection from angle-jitter loop to geometric guarantee. `_min_orbit_for(n, r, sweep)` ensures sibling chord ≥ 2r + margin. Added `parent_r` parameter to prevent parent–child ring overlap. Cross-subtree separation via `effective_r × 1.4`. |
| **v1.3** | Added `_fit_to_canvas()` post-layout scaling so all nodes stay within 800 × 800. Fixed `start_angle` bias (`−π/2 − 0.1π` → `−π/2`). |
| **v1.4** | Added `kind='Lambda'` MNode. Detects `lambda` in `Assign`, `AnnAssign`, `Expr` contexts. Lightning-bolt sigil (polyline), color `#f0c040`. |
| **v1.5** | Added `kind='Comprehension'` MNode. Covers `ListComp`, `SetComp`, `DictComp`, `GeneratorExp`. Double-hexagon + convergence-arrow sigil, color `#60c8f0`. |
| **v1.6** | Label font size made proportional to ring radius (`r × 0.22`). Labels suppressed for `r ≤ 20 px` to prevent overlap on dense layouts. |

---

## Architecture Notes / 実装メモ

**Layout algorithm**  
`layout()` places nodes on a circular arc around their parent center.
Collision-free placement is guaranteed geometrically, not iteratively:

```
dist ≥ max(
    r × 2.0,                          # minimum spread
    orbit × 0.60,                     # orbit-relative floor
    (r + 3) / sin(sweep / 2n),        # sibling chord guarantee
    parent_r + r + 6                  # parent-child clearance
)
```

Nodes with children use `effective_r = r × 1.4` for sibling spacing
to reduce cross-subtree overlap.

**Canvas**  
Fixed 800 × 800 px SVG. `_fit_to_canvas()` applies a uniform scale
(around canvas center) when `max_reach > 372 px`.

---

## License

MIT License

Copyright (c) 2026 mystify_py contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
