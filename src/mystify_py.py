#!/usr/bin/env python3
"""
mystify_py.py  —  Python AST → Mystical-style SVG magical circle

Usage:
    python mystify_py.py input.py                  # → input_mystical.svg
    python mystify_py.py input.py -o output.svg    # → output.svg
    python mystify_py.py input.py --show           # → open in browser
    echo "def f(x): return x*2" | python mystify_py.py -

Requires: Python 3.8+, standard library only.
"""

import ast
import math
import sys
import argparse
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# 1. AST → 内部ノード木
# ============================================================

@dataclass
class MNode:
    """Mysticalリングに対応する内部表現"""
    kind: str                        # FunctionDef / If / For / While / Return / Assign / Call / Expr
    label: str = ''                  # リング下部に表示する短名
    rim_text: str = ''               # リム上を流れるルーンテキスト
    children: list = field(default_factory=list)
    # layout後に設定
    x: float = 0.0
    y: float = 0.0
    r: float = 0.0
    parent_x: float = 0.0
    parent_y: float = 0.0


def _unparse_short(node: ast.AST, maxlen: int = 32) -> str:
    """ast.unparse の結果を maxlen 文字以内に収める"""
    try:
        s = ast.unparse(node)
    except Exception:
        s = '...'
    return s[:maxlen] + ('…' if len(s) > maxlen else '')


def ast_to_mnodes(stmts: list[ast.stmt]) -> list[MNode]:
    """ast.stmt のリストを MNode のリストに変換（再帰）"""
    result = []
    for stmt in stmts:
        node = _convert_stmt(stmt)
        if node:
            result.append(node)
    return result


def _lambda_node(lam: ast.Lambda, name: str = 'λ') -> MNode:
    """ast.Lambda から Lambda MNode を生成する。"""
    args = [a.arg for a in lam.args.args]
    body = _unparse_short(lam.body, 20)
    return MNode(
        kind='Lambda',
        label=name[:12],
        rim_text=f'λ · {name} · ({" · ".join(args)}) → {body}',
    )


_COMP_TYPES = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_COMP_PREFIX = {
    ast.ListComp:     '[',
    ast.SetComp:      '{',
    ast.DictComp:     '{:',
    ast.GeneratorExp: '(',
}
_COMP_SUFFIX = {
    ast.ListComp:     ']',
    ast.SetComp:      '}',
    ast.DictComp:     '}',
    ast.GeneratorExp: ')',
}


def _comprehension_node(comp: ast.expr, name: str = '∀') -> MNode:
    """ListComp / SetComp / DictComp / GeneratorExp から Comprehension MNode を生成する。"""
    prefix = _COMP_PREFIX.get(type(comp), '[')
    suffix = _COMP_SUFFIX.get(type(comp), ']')
    # 最初のジェネレータ節だけ使う
    gen = comp.generators[0] if comp.generators else None
    if gen:
        target = _unparse_short(gen.target, 10)
        iter_ = _unparse_short(gen.iter, 14)
        rim = f'∀ · {name} · {prefix}{target} FOR {target} IN {iter_}{suffix}'
    else:
        rim = f'∀ · {name} · {prefix}…{suffix}'
    return MNode(
        kind='Comprehension',
        label=name[:12],
        rim_text=rim,
    )


def _convert_stmt(stmt: ast.stmt) -> Optional[MNode]:
    if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef):
        args = [a.arg for a in stmt.args.args]
        n = MNode(
            kind='FunctionDef',
            label=stmt.name,
            rim_text=f'DEF · {stmt.name} · ({" · ".join(args)})',
            children=ast_to_mnodes(stmt.body),
        )
        return n

    if isinstance(stmt, ast.ClassDef):
        return MNode(
            kind='ClassDef',
            label=stmt.name,
            rim_text=f'CLASS · {stmt.name}',
            children=ast_to_mnodes(stmt.body),
        )

    if isinstance(stmt, ast.If):
        cond = _unparse_short(stmt.test)
        children = ast_to_mnodes(stmt.body)
        if stmt.orelse:
            children += ast_to_mnodes(stmt.orelse)
        return MNode(
            kind='If',
            label='if',
            rim_text=f'IF · {cond}',
            children=children,
        )

    if isinstance(stmt, ast.For | ast.AsyncFor):
        target = _unparse_short(stmt.target, 16)
        iter_ = _unparse_short(stmt.iter, 16)
        return MNode(
            kind='For',
            label='for',
            rim_text=f'FOR · {target} IN {iter_}',
            children=ast_to_mnodes(stmt.body),
        )

    if isinstance(stmt, ast.While):
        cond = _unparse_short(stmt.test, 24)
        return MNode(
            kind='While',
            label='while',
            rim_text=f'WHILE · {cond}',
            children=ast_to_mnodes(stmt.body),
        )

    if isinstance(stmt, ast.Return):
        val = _unparse_short(stmt.value, 24) if stmt.value else ''
        return MNode(
            kind='Return',
            label='return',
            rim_text=f'RETURN · {val}',
        )

    if isinstance(stmt, ast.Assign):
        # value が Lambda / Comprehension の場合は優先処理
        if isinstance(stmt.value, ast.Lambda):
            return _lambda_node(stmt.value, name=_unparse_short(stmt.targets[0], 12))
        if isinstance(stmt.value, _COMP_TYPES):
            return _comprehension_node(stmt.value, name=_unparse_short(stmt.targets[0], 12))
        targets = ' · '.join(_unparse_short(t, 12) for t in stmt.targets)
        val = _unparse_short(stmt.value, 20)
        return MNode(
            kind='Assign',
            label=_unparse_short(stmt.targets[0], 10),
            rim_text=f'{targets} ← {val}',
        )

    if isinstance(stmt, ast.AugAssign):
        op = ast.unparse(stmt.op).replace('()', '')
        target = _unparse_short(stmt.target, 10)
        val = _unparse_short(stmt.value, 16)
        return MNode(
            kind='Assign',
            label=f'{target}{op}=',
            rim_text=f'{target} {op}= {val}',
        )

    if isinstance(stmt, ast.AnnAssign):
        # value が Lambda / Comprehension の場合は優先処理
        if stmt.value and isinstance(stmt.value, ast.Lambda):
            return _lambda_node(stmt.value, name=_unparse_short(stmt.target, 12))
        if stmt.value and isinstance(stmt.value, _COMP_TYPES):
            return _comprehension_node(stmt.value, name=_unparse_short(stmt.target, 12))
        target = _unparse_short(stmt.target, 10)
        return MNode(
            kind='Assign',
            label=target,
            rim_text=f'ANNOTATE · {target}',
        )

    if isinstance(stmt, ast.Expr):
        if isinstance(stmt.value, ast.Lambda):
            return _lambda_node(stmt.value)
        if isinstance(stmt.value, _COMP_TYPES):
            return _comprehension_node(stmt.value)
        if isinstance(stmt.value, ast.Call):
            func = _unparse_short(stmt.value.func, 16)
            args = ', '.join(_unparse_short(a, 8) for a in stmt.value.args[:3])
            return MNode(
                kind='Call',
                label=func,
                rim_text=f'INVOKE · {func} · ({args})',
            )
        return MNode(
            kind='Expr',
            label=_unparse_short(stmt.value, 14),
            rim_text=_unparse_short(stmt.value, 32),
        )

    if isinstance(stmt, ast.With | ast.AsyncWith):
        return MNode(
            kind='With',
            label='with',
            rim_text='WITH · context manager',
            children=ast_to_mnodes(stmt.body),
        )

    if isinstance(stmt, ast.Try):
        children = ast_to_mnodes(stmt.body)
        for handler in stmt.handlers:
            children += ast_to_mnodes(handler.body)
        return MNode(
            kind='Try',
            label='try',
            rim_text='TRY · except',
            children=children,
        )

    if isinstance(stmt, ast.Import):
        names = ' · '.join(alias.name for alias in stmt.names[:3])
        return MNode(
            kind='Assign',
            label='import',
            rim_text=f'IMPORT · {names}',
        )

    if isinstance(stmt, ast.ImportFrom):
        module = stmt.module or ''
        names = ' · '.join(alias.name for alias in stmt.names[:3])
        return MNode(
            kind='Assign',
            label=f'from {module[:10]}',
            rim_text=f'FROM · {module} · IMPORT · {names}',
        )

    return None


# ============================================================
# 2. レイアウトエンジン
# ============================================================

CANVAS_W = 800
CANVAS_H = 800
CX = CANVAS_W / 2
CY = CANVAS_H / 2


def _min_orbit_for(n: int, ring_r: float, sweep: float = math.pi * 2, margin: float = 6.0) -> float:
    """N個の等角度配置ノードが衝突しない最小orbit半径を幾何的に計算する。

    sweep 角の範囲に N 個を等間隔配置したとき、隣接ノード間の弦長が
    2*ring_r + margin を下回らないための最小 orbit を返す。
    """
    if n <= 1:
        return ring_r * 2.0
    half_gap = sweep / (2 * n)
    return (ring_r + margin / 2) / math.sin(half_gap)


def layout(nodes: list[MNode], cx: float, cy: float,
           orbit: float, start_angle: float, sweep: float,
           depth: int = 0, parent_r: float = 0.0) -> list[MNode]:
    """
    ノードを cx, cy を中心とした orbit 半径の円弧上に配置する。
    子ノードは親ノードを中心として再帰配置する。

    衝突排除は幾何的保証による:
      - 同レベル兄弟ノード: _min_orbit_for() で orbit を必要最小値以上に拡大する
      - 親子間: parent_r + child_r + margin を下限として dist を拡大する
      - キャンバス境界: orbit + ring_r が 370px を超える場合 ring_r を縮小する
    """
    if not nodes:
        return []
    placed: list[MNode] = []
    n = len(nodes)

    # 深さに応じてリング半径を決定
    ring_r = max(24.0, min(orbit * 0.30, 65.0 - depth * 8))

    # 衝突を幾何的に排除する3条件:
    #   1. 兄弟間: _min_orbit_for(sweep) で partial sweep を考慮した弦長を保証
    #      子供を持つノードは実効半径を拡大してサブツリー間の余白を確保する
    #   2. 親子間: parent_r + ring_r + margin の距離を確保
    #   3. 密集回避: ring_r * 2.0 と orbit * 0.60 の大きい方
    has_children = any(node.children for node in nodes)
    effective_r = ring_r * (1.4 if has_children else 1.0)
    min_sibling = _min_orbit_for(n, effective_r, sweep)
    min_parent_child = parent_r + ring_r + 6.0
    dist = max(ring_r * 2.0, orbit * 0.60, min_sibling, min_parent_child)

    # キャンバス境界 (370px) を超える場合は ring_r を縮小して再計算
    canvas_limit = 370.0
    if dist + ring_r > canvas_limit:
        ring_r = max(10.0, canvas_limit - dist)
        effective_r = ring_r * (1.4 if has_children else 1.0)
        min_sibling = _min_orbit_for(n, effective_r, sweep)
        min_parent_child = parent_r + ring_r + 6.0
        dist = max(ring_r * 2.0, orbit * 0.60, min_sibling, min_parent_child)

    for i, node in enumerate(nodes):
        angle = start_angle + (sweep / n) * i + sweep / n / 2
        node.x = cx + math.cos(angle) * dist
        node.y = cy + math.sin(angle) * dist
        node.r = ring_r
        node.parent_x = cx
        node.parent_y = cy
        placed.append(node)

        if node.children:
            sub_sweep = math.pi * 0.85
            sub_start = angle - sub_sweep / 2
            sub_orbit = ring_r * 2.4
            placed += layout(
                node.children, node.x, node.y,
                sub_orbit, sub_start, sub_sweep, depth + 1, parent_r=ring_r
            )

    return placed


def _fit_to_canvas(placed: list[MNode], padding: float = 28.0) -> None:
    """全ノードがキャンバス内に収まるようキャンバス中心を軸に等比縮小する。

    各ノードの「外縁」（中心からの距離 + 半径）が canvas_limit を超えた場合のみ
    scale を適用する。拡大は行わない。parent_x/y も同一変換で更新する。
    """
    if not placed:
        return
    canvas_limit = min(CX, CY) - padding  # 400 - 28 = 372

    max_reach = max(
        math.sqrt((n.x - CX) ** 2 + (n.y - CY) ** 2) + n.r
        for n in placed
    )
    if max_reach <= canvas_limit:
        return

    scale = canvas_limit / max_reach
    for n in placed:
        n.x = CX + (n.x - CX) * scale
        n.y = CY + (n.y - CY) * scale
        n.r = n.r * scale
        n.parent_x = CX + (n.parent_x - CX) * scale
        n.parent_y = CY + (n.parent_y - CY) * scale


def compute_layout(nodes: list[MNode]) -> list[MNode]:
    """トップレベルノードのレイアウトを計算し、キャンバスに収める。"""
    orbit = min(CX, CY) * 0.72
    placed = layout(nodes, CX, CY, orbit, -math.pi / 2, math.pi * 2)
    _fit_to_canvas(placed)
    return placed


# ============================================================
# 3. SVG 描画
# ============================================================

# Mystical準拠カラー
COLORS = {
    'FunctionDef': '#c8a96e',
    'ClassDef':    '#dbbe88',
    'If':          '#e8a84e',
    'For':         '#4ecdc4',
    'While':       '#3ab8b0',
    'Return':      '#e05c5c',
    'Assign':      '#a0c8a0',
    'Call':        '#c0a0e0',
    'Expr':        '#7a7890',
    'With':        '#80b0d0',
    'Try':         '#d080a0',
    'Lambda':        '#f0c040',
    'Comprehension': '#60c8f0',
}
BG_COLOR = '#0a0a0f'


def _poly_pts(cx, cy, r, n_pts, inner_r=None, phase=0):
    """星形または正多角形の points 文字列"""
    pts = []
    use_inner = inner_r is not None
    total = n_pts * 2 if use_inner else n_pts
    for i in range(total):
        angle = phase + (2 * math.pi / total) * i - math.pi / 2
        rad = (inner_r if (use_inner and i % 2 == 1) else r)
        pts.append(f'{cx + math.cos(angle)*rad:.2f},{cy + math.sin(angle)*rad:.2f}')
    return ' '.join(pts)


def _spiral_d(cx, cy, r, turns=2.2, steps=60):
    """スパイラルのパス d 属性"""
    parts = [f'M {cx:.2f} {cy:.2f}']
    for i in range(1, steps + 1):
        t = i / steps
        angle = t * turns * 2 * math.pi - math.pi / 2
        rad = t * r * 0.85
        parts.append(f'L {cx + math.cos(angle)*rad:.2f} {cy + math.sin(angle)*rad:.2f}')
    return ' '.join(parts)


def draw_sigil(parent: ET.Element, cx, cy, r, kind, col):
    """内部シジルを描画（Mystical準拠）"""
    g = ET.SubElement(parent, 'g')

    if kind == 'FunctionDef':
        # 六芒星 + 中心点
        ET.SubElement(g, 'polygon', points=_poly_pts(cx, cy, r*0.88, 6, r*0.40),
                      fill='none', stroke=col, **{'stroke-width': f'{r*0.07:.2f}', 'opacity': '0.85'})
        ET.SubElement(g, 'circle', cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r*0.16:.2f}',
                      fill=col, opacity='0.6')

    elif kind == 'ClassDef':
        ET.SubElement(g, 'polygon', points=_poly_pts(cx, cy, r*0.85, 8, r*0.38),
                      fill='none', stroke=col, **{'stroke-width': f'{r*0.06:.2f}', 'opacity': '0.8'})
        ET.SubElement(g, 'circle', cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r*0.22:.2f}',
                      fill='none', stroke=col, **{'stroke-width': f'{r*0.08:.2f}', 'opacity': '0.5'})

    elif kind == 'If':
        # 三角形（分岐）+ フォーク線
        pts = _poly_pts(cx, cy, r*0.82, 3)
        ET.SubElement(g, 'polygon', points=pts, fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.08:.2f}', 'opacity': '0.85'})
        ET.SubElement(g, 'line',
                      x1=f'{cx:.2f}', y1=f'{cy+r*0.1:.2f}',
                      x2=f'{cx-r*0.4:.2f}', y2=f'{cy+r*0.62:.2f}',
                      stroke=col, **{'stroke-width': f'{r*0.06:.2f}', 'opacity': '0.6'})
        ET.SubElement(g, 'line',
                      x1=f'{cx:.2f}', y1=f'{cy+r*0.1:.2f}',
                      x2=f'{cx+r*0.4:.2f}', y2=f'{cy+r*0.62:.2f}',
                      stroke=col, **{'stroke-width': f'{r*0.06:.2f}', 'opacity': '0.6'})

    elif kind in ('For', 'While'):
        ET.SubElement(g, 'path', d=_spiral_d(cx, cy, r),
                      fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.07:.2f}', 'opacity': '0.82'})
        if kind == 'While':
            ET.SubElement(g, 'circle', cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r*0.28:.2f}',
                          fill='none', stroke=col,
                          **{'stroke-width': f'{r*0.05:.2f}', 'opacity': '0.45'})

    elif kind == 'Return':
        # 矢印シジル
        ET.SubElement(g, 'line',
                      x1=f'{cx-r*0.6:.2f}', y1=f'{cy:.2f}',
                      x2=f'{cx+r*0.38:.2f}', y2=f'{cy:.2f}',
                      stroke=col, **{'stroke-width': f'{r*0.1:.2f}'})
        head = f'{cx+r*0.38:.2f},{cy-r*0.26:.2f} {cx+r*0.76:.2f},{cy:.2f} {cx+r*0.38:.2f},{cy+r*0.26:.2f}'
        ET.SubElement(g, 'polygon', points=head, fill=col)

    elif kind == 'Assign':
        # ＝記号
        for dy in (-0.15, 0.15):
            ET.SubElement(g, 'line',
                          x1=f'{cx-r*0.5:.2f}', y1=f'{cy+r*dy:.2f}',
                          x2=f'{cx+r*0.5:.2f}', y2=f'{cy+r*dy:.2f}',
                          stroke=col, **{'stroke-width': f'{r*0.08:.2f}'})

    elif kind == 'Call':
        ET.SubElement(g, 'circle', cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r*0.5:.2f}',
                      fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.06:.2f}', 'opacity': '0.6'})
        ET.SubElement(g, 'circle', cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r*0.2:.2f}',
                      fill=col, opacity='0.4')

    elif kind == 'With':
        # 開いた括弧 (コンテキスト)
        ET.SubElement(g, 'path',
                      d=f'M {cx-r*0.2:.2f} {cy-r*0.7:.2f} Q {cx-r*0.6:.2f} {cy:.2f} {cx-r*0.2:.2f} {cy+r*0.7:.2f}',
                      fill='none', stroke=col, **{'stroke-width': f'{r*0.08:.2f}'})
        ET.SubElement(g, 'path',
                      d=f'M {cx+r*0.2:.2f} {cy-r*0.7:.2f} Q {cx+r*0.6:.2f} {cy:.2f} {cx+r*0.2:.2f} {cy+r*0.7:.2f}',
                      fill='none', stroke=col, **{'stroke-width': f'{r*0.08:.2f}'})

    elif kind == 'Try':
        # 盾形
        pts = f'{cx:.2f},{cy-r*0.8:.2f} {cx+r*0.65:.2f},{cy-r*0.3:.2f} {cx+r*0.65:.2f},{cy+r*0.2:.2f} {cx:.2f},{cy+r*0.8:.2f} {cx-r*0.65:.2f},{cy+r*0.2:.2f} {cx-r*0.65:.2f},{cy-r*0.3:.2f}'
        ET.SubElement(g, 'polygon', points=pts, fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.07:.2f}', 'opacity': '0.8'})

    elif kind == 'Lambda':
        # 稲妻シジル: 右上→左中→右下へ折れるジグザグ3点 + 下部に小さな λ 風水平線
        # スパイラル（For/While）と明確に区別するため直線のみで構成する
        pts = (
            f'{cx+r*0.22:.2f},{cy-r*0.82:.2f} '   # 上端（右寄り）
            f'{cx-r*0.25:.2f},{cy-r*0.05:.2f} '   # 中折り点（左寄り）
            f'{cx+r*0.15:.2f},{cy-r*0.05:.2f} '   # 中折り点（右寄り・くびれ）
            f'{cx-r*0.22:.2f},{cy+r*0.82:.2f}'    # 下端（左寄り）
        )
        ET.SubElement(g, 'polyline', points=pts,
                      fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.13:.2f}',
                         'stroke-linecap': 'round', 'stroke-linejoin': 'round',
                         'opacity': '0.88'})
        # λ の底辺を示す短い横線
        ET.SubElement(g, 'line',
                      x1=f'{cx-r*0.40:.2f}', y1=f'{cy+r*0.82:.2f}',
                      x2=f'{cx+r*0.12:.2f}', y2=f'{cy+r*0.82:.2f}',
                      stroke=col, **{'stroke-width': f'{r*0.08:.2f}', 'opacity': '0.55'})

    elif kind == 'Comprehension':
        # 蜂の巣シジル: 外側六角形 + 内側小六角形（収集・反復のイメージ）
        # スパイラル（曲線）・稲妻（折れ線）と異なり、静的な多角形で区別する
        ET.SubElement(g, 'polygon',
                      points=_poly_pts(cx, cy, r * 0.88, 6),
                      fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.08:.2f}', 'opacity': '0.85'})
        ET.SubElement(g, 'polygon',
                      points=_poly_pts(cx, cy, r * 0.48, 6, phase=math.pi / 6),
                      fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.06:.2f}', 'opacity': '0.55'})
        # 中心点（収集先）
        ET.SubElement(g, 'circle',
                      cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r * 0.12:.2f}',
                      fill=col, opacity='0.70')
        # 6頂点から中心へ向かう矢印線（反復収集のイメージ）
        for i in range(6):
            angle = math.pi / 6 + i * math.pi / 3  # 内側六角形の頂点角度
            ox = cx + math.cos(angle) * r * 0.42
            oy = cy + math.sin(angle) * r * 0.42
            ix = cx + math.cos(angle) * r * 0.18
            iy = cy + math.sin(angle) * r * 0.18
            ET.SubElement(g, 'line',
                          x1=f'{ox:.2f}', y1=f'{oy:.2f}',
                          x2=f'{ix:.2f}', y2=f'{iy:.2f}',
                          stroke=col,
                          **{'stroke-width': f'{r*0.045:.2f}', 'opacity': '0.45'})

    else:
        ET.SubElement(g, 'circle', cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r*0.35:.2f}',
                      fill='none', stroke=col,
                      **{'stroke-width': f'{r*0.05:.2f}', 'stroke-dasharray': '3,3', 'opacity': '0.6'})


def draw_ring(parent: ET.Element, node: MNode, defs: ET.Element):
    col = COLORS.get(node.kind, '#888888')
    cx, cy, r = node.x, node.y, node.r
    inner_r = r * 0.62

    g = ET.SubElement(parent, 'g', id=f'ring_{id(node)}')

    # 外リング
    ET.SubElement(g, 'circle',
                  cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{r:.2f}',
                  fill=f'{col}0a', stroke=col,
                  **{'stroke-width': f'{r*0.065:.2f}'})

    # 内リング（破線）
    dash = f'{r*0.18:.1f},{r*0.12:.1f}'
    ET.SubElement(g, 'circle',
                  cx=f'{cx:.2f}', cy=f'{cy:.2f}', r=f'{inner_r:.2f}',
                  fill='none', stroke=col,
                  **{'stroke-width': f'{r*0.035:.2f}',
                     'stroke-dasharray': dash, 'opacity': '0.65'})

    # 内部シジル
    draw_sigil(g, cx, cy, r * 0.40, node.kind, col)

    # スタートマーカー（錬金術「作業完了」十字）
    mx = cx + r
    my = cy
    marker_g = ET.SubElement(g, 'g')
    ET.SubElement(marker_g, 'circle',
                  cx=f'{mx:.2f}', cy=f'{my:.2f}', r=f'{r*0.10:.2f}',
                  fill=BG_COLOR, stroke=col, **{'stroke-width': f'{r*0.04:.2f}'})
    d = r * 0.06
    for x1, y1, x2, y2 in [(mx-d,my,mx+d,my),(mx,my-d,mx,my+d)]:
        ET.SubElement(marker_g, 'line',
                      x1=f'{x1:.2f}',y1=f'{y1:.2f}',
                      x2=f'{x2:.2f}',y2=f'{y2:.2f}',
                      stroke=col, **{'stroke-width': f'{r*0.025:.2f}'})

    # リムテキスト（反時計回りに流れる）
    if node.rim_text and r > 23:
        rim_r = (r + inner_r) / 2
        path_id = f'rimpath_{id(node)}'
        ET.SubElement(defs, 'path',
                      id=path_id,
                      d=(f'M {cx-rim_r:.2f} {cy:.2f} '
                         f'A {rim_r:.2f} {rim_r:.2f} 0 1 1 '
                         f'{cx+rim_r-0.001:.3f} {cy:.2f}'))
        tp_el = ET.SubElement(g, 'text',
                               **{'font-family': 'monospace',
                                  'font-size': f'{max(rim_r*0.18, 6.5):.1f}',
                                  'fill': col, 'opacity': '0.5',
                                  'letter-spacing': '1.5'})
        tp = ET.SubElement(tp_el, 'textPath', href=f'#{path_id}')
        tp.text = node.rim_text

    # ラベル（リング下）
    # フォントサイズはリング半径に比例させ、絶対下限は設けない。
    # r が小さい（≤20px）場合はラベル自体を省略して重なりを防ぐ。
    if node.label and r > 20:
        fs = r * 0.22
        lbl = ET.SubElement(g, 'text',
                             x=f'{cx:.2f}', y=f'{cy+r+fs*1.4:.2f}',
                             **{'text-anchor': 'middle',
                                'font-family': 'serif',
                                'font-size': f'{fs:.1f}',
                                'fill': col, 'opacity': '0.88',
                                'letter-spacing': '1'})
        lbl.text = node.label[:14]


def build_svg(placed: list[MNode], source_name: str = '') -> ET.Element:
    W, H = CANVAS_W, CANVAS_H

    svg = ET.Element('svg',
                     xmlns='http://www.w3.org/2000/svg',
                     viewBox=f'0 0 {W} {H}',
                     width=str(W), height=str(H))

    defs = ET.SubElement(svg, 'defs')

    # 背景
    ET.SubElement(svg, 'rect', width=str(W), height=str(H), fill=BG_COLOR)

    # 背景装飾：コンパスリング
    for r_dec, op in [(320, '0.10'), (295, '0.05')]:
        ET.SubElement(svg, 'circle',
                      cx=f'{CX:.0f}', cy=f'{CY:.0f}', r=str(r_dec),
                      fill='none', stroke='#c8a96e',
                      **{'stroke-width': '0.4', 'opacity': op})
    # コンパス線
    for deg in range(0, 360, 45):
        rad = deg * math.pi / 180
        ET.SubElement(svg, 'line',
                      x1=f'{CX+math.cos(rad)*32:.1f}', y1=f'{CY+math.sin(rad)*32:.1f}',
                      x2=f'{CX+math.cos(rad)*320:.1f}', y2=f'{CY+math.sin(rad)*320:.1f}',
                      stroke='#c8a96e', **{'stroke-width': '0.3', 'opacity': '0.07'})

    # 中心マスターリング
    ET.SubElement(svg, 'circle', cx=f'{CX:.0f}', cy=f'{CY:.0f}', r='26',
                  fill='#c8a96e08', stroke='#c8a96e',
                  **{'stroke-width': '1.2', 'opacity': '0.45'})
    ET.SubElement(svg, 'circle', cx=f'{CX:.0f}', cy=f'{CY:.0f}', r='12',
                  fill='none', stroke='#c8a96e',
                  **{'stroke-width': '0.6', 'opacity': '0.35'})
    ET.SubElement(svg, 'circle', cx=f'{CX:.0f}', cy=f'{CY:.0f}', r='4',
                  fill='#c8a96e', opacity='0.35')

    # 接続線
    for node in placed:
        col = COLORS.get(node.kind, '#888888')
        ET.SubElement(svg, 'line',
                      x1=f'{node.parent_x:.2f}', y1=f'{node.parent_y:.2f}',
                      x2=f'{node.x:.2f}', y2=f'{node.y:.2f}',
                      stroke=col, **{'stroke-width': '0.7',
                                     'opacity': '0.30',
                                     'stroke-dasharray': '4,6'})
        ET.SubElement(svg, 'circle',
                      cx=f'{node.parent_x:.2f}', cy=f'{node.parent_y:.2f}',
                      r='2.4', fill=col, opacity='0.35')

    # リング描画
    for node in placed:
        draw_ring(svg, node, defs)

    # タイトル
    title_text = f'✦  MYSTICAL · {source_name}  ✦' if source_name else '✦  MYSTICAL PYTHON  ✦'
    ET.SubElement(svg, 'text',
                  x=f'{CX:.0f}', y='22',
                  **{'text-anchor': 'middle',
                     'font-family': 'serif',
                     'font-size': '11',
                     'fill': '#c8a96e',
                     'opacity': '0.38',
                     'letter-spacing': '4'}).text = title_text

    return svg


# ============================================================
# 4. メインエントリ
# ============================================================

def convert(source: str, source_name: str = '') -> str:
    """Pythonソース文字列 → SVG文字列"""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise ValueError(f'SyntaxError: {e}') from e

    mnodes = ast_to_mnodes(tree.body)
    if not mnodes:
        raise ValueError('対応する構文ノードが見つかりませんでした')

    placed = compute_layout(mnodes)
    svg_el = build_svg(placed, source_name)

    ET.indent(svg_el, space='  ')
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(svg_el, encoding='unicode')


def main():
    parser = argparse.ArgumentParser(
        description='Python AST → Mystical-style SVG magical circle',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent('''\
            Examples:
              python mystify_py.py sample.py
              python mystify_py.py sample.py -o magic.svg
              python mystify_py.py sample.py --show
              echo "def f(x): return x+1" | python mystify_py.py -
        ''')
    )
    parser.add_argument('input', help='Pythonファイルパス（"-" で stdin）')
    parser.add_argument('-o', '--output', default='', help='出力SVGパス（省略時: <input>_mystical.svg）')
    parser.add_argument('--show', action='store_true', help='生成後にブラウザで開く')
    args = parser.parse_args()

    # ソース読み込み
    if args.input == '-':
        source = sys.stdin.read()
        source_name = 'stdin'
    else:
        p = Path(args.input)
        if not p.exists():
            print(f'Error: {p} が見つかりません', file=sys.stderr)
            sys.exit(1)
        source = p.read_text(encoding='utf-8')
        source_name = p.stem

    # 変換
    try:
        svg_str = convert(source, source_name)
    except ValueError as e:
        print(f'Error: {e}', file=sys.stderr)
        sys.exit(1)

    # 出力パス決定
    if args.output:
        out_path = Path(args.output)
    elif args.input == '-':
        out_path = Path('stdin_mystical.svg')
    else:
        out_path = Path(args.input).with_name(source_name + '_mystical.svg')

    out_path.write_text(svg_str, encoding='utf-8')
    print(f'✦  {out_path}  に出力しました')

    # ブラウザで開く
    if args.show:
        import webbrowser
        webbrowser.open(out_path.resolve().as_uri())


if __name__ == '__main__':
    main()
