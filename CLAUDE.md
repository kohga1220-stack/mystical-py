# CLAUDE.md — mystify_py プロジェクト

## プロジェクト概要

**mystify_py** は Python ソースコードを AST 解析し、
Mystical プログラミング言語（https://suberic.net/~dmm/projects/mystical/README.html）
のスタイルに倣った魔法陣風 SVG 画像に変換するツール。

- 入力: 任意の Python ソースファイル（.py）
- 出力: SVG ファイル（標準ライブラリのみ、依存ゼロ）
- 対象 Python: 3.8+

---

## ディレクトリ構成

```
mystical_project/
├── CLAUDE.md                  ← このファイル
├── src/
│   └── mystify_py.py          ← メイン実装（唯一のソース）
├── tests/
│   └── test_mystify.py        ← テストスイート
├── examples/
│   ├── gcd.py                 ← サンプル: ユークリッド互除法
│   └── fibonacci.py           ← サンプル: フィボナッチ+クラス
└── .claude/
    └── agents/
        ├── designer.md        ← SVG美観・Mystical記法の専門家
        ├── architect.md       ← 設計・AST変換の専門家
        ├── evaluator.md       ← 品質評価・テストの専門家
        └── refactor.md        ← リファクタリング実行エージェント
```

---

## 設計原則（変更禁止）

1. **標準ライブラリのみ** — `ast`, `math`, `xml.etree.ElementTree`, `pathlib`, `argparse` のみ使用。pip install は一切不要にすること。
2. **単一ファイル構成** — `src/mystify_py.py` 1ファイルで完結させる。
3. **Mystical準拠のシジル** — 各 AST ノードと記号の対応は Mystical の仕様を踏襲する（README参照）。
4. **SVG出力のみ** — PNG変換は行わない（外部ライブラリ不要のため）。

---

## 現在の実装の既知の課題

以下は未解決の問題として記録する。エージェントはこれらを参照して作業すること。

- [x] **レイアウト衝突** — 幾何的保証に切り替え。`_min_orbit_for(n, r, sweep)` で兄弟間の弦長を保証、`parent_r` で親子間を保証、`effective_r*1.4` でサブツリー間余白を確保。全テストケースで実際の重なりゼロ。
- [x] **深いネストの視認性** — 最小半径22→24px、リムテキスト閾値26→23pxに緩和。4階層目までリムテキスト表示確認済み。
- [ ] **フォント依存** — `serif` フォント指定が環境依存。Webフォント非埋め込み。
- [ ] **リムテキストのはみ出し** — 長い条件式がリム外に溢れる場合がある。
- [x] **ASTノードの網羅性 (import)** — `ast.Import` / `ast.ImportFrom` を追加。import単体ファイルのValueErrorを解消。
- [x] **ASTノードの網羅性 (lambda)** — `ast.Lambda` を `kind='Lambda'` MNodeとして独立対応。`Assign`/`AnnAssign`/`Expr` の value が Lambda のケースをすべて捕捉。シジルは稲妻（polyline）、カラー `#f0c040`。
- [x] **ASTノードの網羅性 (comprehension)** — `ast.ListComp`/`SetComp`/`DictComp`/`GeneratorExp` を `kind='Comprehension'` MNodeとして独立対応。`Assign`/`AnnAssign`/`Expr` のすべての文脈を捕捉。シジルは二重六角形＋6本の収束矢印線（蜂の巣）、カラー `#60c8f0`。
- [x] **テストカバレッジ 0%** — `tests/test_mystify.py` を作成。36テスト全pass。

---

## コーディング規約

- 関数・変数名: snake_case
- 型ヒント: 積極的に使用（Python 3.10+ の `X | Y` 記法可）
- docstring: 公開関数には必ず記述（Google スタイル）
- 行長: 100文字以内
- コメント: 日本語可

---

## 評価基準

SVGの品質評価には以下の観点を使うこと:

| 観点 | 内容 |
|------|------|
| 構造忠実性 | ASTの階層がリング構造に正しく反映されているか |
| Mystical準拠度 | 元Mysticalの記法・シジルに沿っているか |
| 可読性 | 生成SVGを人間が見てプログラム構造を読み取れるか |
| 美観 | 魔道書・魔法陣としての視覚的完成度 |
| 堅牢性 | 様々なPythonコードに対してクラッシュしないか |

---

## 参照リソース

- Mystical本家README: https://suberic.net/~dmm/projects/mystical/README.html
- Mystical GitHub: https://github.com/denismm/mystical_ps
- Python ast モジュール: https://docs.python.org/3/library/ast.html
