#!/usr/bin/env python3
"""Render a project-flow spec (JSON) into one self-contained HTML page of SVG diagrams.

usage: render.py spec.json out.html [svg_dir]

With svg_dir, every figure is also written there as a standalone SVG (fig-1.svg, ...) that
follows the viewer's light or dark theme, for a README or a document.

Spec shape (see ../examples/software-factory.json):
{
  "title": str, "subtitle": str,
  "name": str,                               # optional: short page title (2-4 words)
  "architecture": {"heading": str, "caption": str,
      "layers": ["Clients", "API", ...],     # optional: one name per row
      "rows": [[node, ...], ...],            # top row first
      "edges": [{"from": id, "to": id, "label": str, "dashed": bool}]},
  "flows": [{"heading": str, "caption": str, "per_row": 3,
      "steps": [node | [node, node]]}],      # a list inside steps = parallel branches
  "data": {                                  # optional: the "Data models" tab
      "stores": {...},                       # same shape as "architecture": where data lives (offline db, server db, ...)
      "models": [{"heading": str, "caption": str, "store": "Offline database (Core Data)",
          "layers": [...], "rows": [[entity, ...], ...],
          "relations": [{"from": id, "to": id, "card": "1 : many", "label": str, "dashed": bool}]}]},
  "legend": bool
}
node = {"id": str, "title": str, "files": ["path/file.py: symbol()"], "note": str, "kind": str}
kind: ui | cli | api | logic | data | model | external | entity | dto | other   (sets the colour)
entity = node + {"main": bool, "fields": ["name: Type", ...]}   (kind defaults to "entity")
Every node should carry "files": that is the point of the diagram.

The page has one tab per group (Architecture, Flows, Data models). "out.html?tab=tab-flows" or
"?tab=tab-data" opens that tab directly, which is how to screenshot each one.

Architecture edges are drawn at right angles. Each one gets its own lane between two
layers, and an edge that skips a layer goes around the boxes in between.
"""
import html
import json
import sys

W = 1000
KINDS = {"ui": "web", "cli": "cli", "api": "api", "logic": "mod", "data": "db", "model": "ml", "external": "ext",
         "entity": "ent", "dto": "api", "other": "oth"}
esc = html.escape


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# --- Text ---------------------------------------------------------------------------


def wrap(text, width_px, ch):
    """Break text into lines of at most width_px, at spaces, or inside a long path after a / or _."""
    n = max(8, int(width_px / ch))
    out, line = [], ""
    for word in str(text).split():
        while len(word) > n:
            if line:
                out.append(line)
                line = ""
            cut = max(word.rfind("/", 0, n), word.rfind("_", 0, n)) + 1
            if cut < n // 2:  # no separator: break a CamelCase name at a capital, else anywhere
                caps = [i for i in range(n // 2, min(n, len(word) - 1) + 1) if word[i].isupper() and word[i - 1].islower()]
                cut = caps[-1] if caps else n
            out.append(word[:cut])
            word = word[cut:]
        if len(line) + len(word) + (1 if line else 0) > n:
            out.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        out.append(line)
    return out


def layout_node(n, w):
    """Lines of a block: (css class, [(span class, text)], line height)."""
    tw = w - 28
    rows = [("t", [("", l)], 17) for l in wrap(n["title"], tw - (46 if n.get("main") else 0), 7.2)]
    first = True
    for f in n.get("files", []):
        seen = False  # past the colon: the rest is the symbol
        for l in wrap(f, tw, 6.95):
            if seen:
                segs = [("y", l)]
            elif ": " in l:
                a, b = l.split(": ", 1)
                segs, seen = [("p", a + ": "), ("y", b)], True
            else:
                segs, seen = [("p", l)], l.endswith(":")
            rows.append(("f", segs, 19 if first else 15.5))
            first = False
    if n.get("fields"):
        rows.append(("hr", [], 11))
        for f in n["fields"]:
            for i, l in enumerate(wrap(f, tw, 6.95)):
                if i == 0 and ": " in l:
                    a, b = l.split(": ", 1)
                    segs = [("n", a), ("ty", ": " + b)]
                else:
                    segs = [("n" if i == 0 else "ty", l)]
                rows.append(("fd", segs, 16))
    if n.get("note"):
        if n.get("fields"):
            rows.append(("hr", [], 11))
        rows += [("s", [("", l)], 16) for l in wrap(n["note"], tw, 6.2)]
    return rows


def node_h(n, w):
    return 20 + sum(lh for _, _, lh in layout_node(n, w))


def draw_node(n, x, y, w, h, badge=None):
    k = KINDS.get(n.get("kind", "other"), "oth")
    tx, anchor = x + 16, ""
    s = f'<rect class="b k-{k}{" main" if n.get("main") else ""}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8"/>'
    s += f'<rect class="ac a-{k}" x="{x + 6:.1f}" y="{y + 9:.1f}" width="3" height="{h - 18:.1f}" rx="1.5"/>'
    ty = y + 6
    for cls, segs, lh in layout_node(n, w):
        ty += lh
        if cls == "hr":
            s += f'<line class="hr" x1="{tx:.1f}" y1="{ty - 3:.1f}" x2="{x + w - 12:.1f}" y2="{ty - 3:.1f}"/>'
            continue
        inner = "".join(f'<tspan class="{c}">{esc(t)}</tspan>' if c else esc(t) for c, t in segs)
        s += f'<text class="{cls}" x="{tx:.1f}" y="{ty:.1f}"{anchor}>{inner}</text>'
    if n.get("main"):
        s += f'<rect class="a-{k}" x="{x + w - 50:.1f}" y="{y + 9:.1f}" width="40" height="16" rx="8"/>'
        s += f'<text class="mt" x="{x + w - 30:.1f}" y="{y + 20.5:.1f}" text-anchor="middle">MAIN</text>'
    if badge:
        bw = max(20, 8 + 6.4 * len(badge))
        s += f'<rect class="bd" x="{x - 7:.1f}" y="{y - 9:.1f}" width="{bw:.1f}" height="20" rx="10"/>'
        s += f'<text class="bt" x="{x - 7 + bw / 2:.1f}" y="{y + 5:.1f}" text-anchor="middle">{esc(badge)}</text>'
    return s


# --- Lines ---------------------------------------------------------------------------


def sign(v):
    return (v > 0) - (v < 0)


def rpath(pts, dashed=False, r=7):
    """A path through pts with rounded corners and an arrowhead at the end."""
    p = [pts[0]]
    for q in pts[1:]:
        if abs(q[0] - p[-1][0]) > 0.5 or abs(q[1] - p[-1][1]) > 0.5:
            p.append(q)
    d = f"M{p[0][0]:.1f},{p[0][1]:.1f}"
    for i in range(1, len(p) - 1):
        (x0, y0), (x1, y1), (x2, y2) = p[i - 1], p[i], p[i + 1]
        rr = min(r, (abs(x1 - x0) + abs(y1 - y0)) / 2, (abs(x2 - x1) + abs(y2 - y1)) / 2)
        d += f" L{x1 - rr * sign(x1 - x0):.1f},{y1 - rr * sign(y1 - y0):.1f}"
        d += f" Q{x1:.1f},{y1:.1f} {x1 + rr * sign(x2 - x1):.1f},{y1 + rr * sign(y2 - y1):.1f}"
    d += f" L{p[-1][0]:.1f},{p[-1][1]:.1f}"
    return f'<path class="a{" d" if dashed else ""}" d="{d}" marker-end="url(#ah)"/>'


def label_w(text):
    return len(text) * 6.1 + 16 if text else 0


def pill(cx, cy, text):
    w = label_w(text)
    return (f'<rect class="pl" x="{cx - w / 2:.1f}" y="{cy - 9.5:.1f}" width="{w:.1f}" height="19" rx="9.5"/>'
            f'<text class="l" x="{cx:.1f}" y="{cy + 3.8:.1f}" text-anchor="middle">{esc(text)}</text>')


DEFS = ('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" '
        'orient="auto-start-reverse"><path d="M0,0.8 L10,5 L0,9.2 z" fill="currentColor"/></marker></defs>')


SVG_COUNT = [0]


def svg(height, label, body):
    # Each figure gets its own arrowhead marker: one defined in a hidden tab would not be drawn.
    SVG_COUNT[0] += 1
    out = f'<svg viewBox="0 0 {W} {height:.0f}" role="img" aria-label="{esc(label)}">{DEFS}{body}</svg>'
    return out.replace('id="ah"', f'id="ah{SVG_COUNT[0]}"').replace("url(#ah)", f"url(#ah{SVG_COUNT[0]})")


# --- Architecture figure ----------------------------------------------------------------


def architecture(arch, max_w=None):
    rows = [[r.get("label", ""), r["nodes"]] if isinstance(r, dict) else ["", r] for r in arch["rows"]]
    for i, name in enumerate(arch.get("layers", [])[: len(rows)]):
        rows[i][0] = name
    nrows = len(rows)
    left, right, gap = 58, 44, 22  # the side margins are corridors for edges that skip a layer
    LC, RC = 34, W - 22

    # A labelled arrow between two neighbours needs a gap wide enough for its label.
    where = {nd["id"]: (ri, ci) for ri, (_, nodes) in enumerate(rows) for ci, nd in enumerate(nodes)}
    row_gap = [gap] * nrows
    for spec in arch.get("edges", []):
        if spec["from"] in where and spec["to"] in where and spec.get("label"):
            (ra, ca), (rb, cb) = where[spec["from"]], where[spec["to"]]
            if ra == rb and abs(ca - cb) == 1:
                row_gap[ra] = max(row_gap[ra], label_w(spec["label"]) + 24)

    # 1. Where every block sits, left to right.
    G = {}
    for ri, (_, nodes) in enumerate(rows):
        n, rg = len(nodes), row_gap[ri]
        w = (W - left - right - rg * (n - 1)) / n
        x0 = left
        if max_w and w > max_w:
            w = max_w
            x0 = left + (W - left - right - n * w - rg * (n - 1)) / 2
        h = max(node_h(nd, w) for nd in nodes)
        for ci, nd in enumerate(nodes):
            G[nd["id"]] = {"x": x0 + ci * (w + rg), "w": w, "h": h, "row": ri, "col": ci, "n": nd}

    def cx(g):
        return g["x"] + g["w"] / 2

    def zone_end(g):  # right edge of the layer name above g: an arrow must not run through it
        layer = rows[g["row"]][0]
        return left + len(layer) * 8.6 + 16 if layer else 0

    def near(g, v):  # a point on g's edge, pulled towards v but kept around the middle
        return clamp(v, cx(g) - g["w"] / 4, cx(g) + g["w"] / 4)

    # 2. Classify the edges and ask for a port on each block.
    E, ports = [], {}

    def port(nid, side, e, key, want, far):
        ports.setdefault((nid, side), []).append((want, far, e, key))

    for spec in arch.get("edges", []):
        for end in ("from", "to"):
            if spec[end] not in G:
                sys.exit(f'edge {spec}: no node with id "{spec[end]}"')
        a, b = G[spec["from"]], G[spec["to"]]
        e = {"a": a, "b": b, "label": spec.get("label"), "dashed": spec.get("dashed", False)}
        E.append(e)
        if a["row"] == b["row"]:
            if abs(a["col"] - b["col"]) == 1 or nrows == 1:
                e["kind"] = "side"
                continue
            e["kind"] = "loop"  # same layer, not neighbours: go through the space below (or above)
            e["gap"] = a["row"] if a["row"] < nrows - 1 else a["row"] - 1
            e["side"] = "bot" if e["gap"] == a["row"] else "top"
            port(spec["from"], e["side"], e, "xa", near(a, cx(b)), cx(b))
            port(spec["to"], e["side"], e, "xb", near(b, cx(a)), cx(a))
            continue
        up = a["row"] > b["row"]
        t, u = (b, a) if up else (a, b)  # t is the upper block, u the lower
        tid, uid = (spec["to"], spec["from"]) if up else (spec["from"], spec["to"])
        e.update(up=up, t=t, u=u, tid=tid, uid=uid)
        if u["row"] - t["row"] == 1:
            e["kind"] = "adj"
            lo, hi = max(t["x"], u["x"], zone_end(u) - 22) + 22, min(t["x"] + t["w"], u["x"] + u["w"]) - 22
            if lo <= hi:  # the blocks overlap: a straight vertical line is possible
                wt = wu = clamp(cx(t if t["w"] <= u["w"] else u), lo, hi)
            else:
                wt, wu = near(t, cx(u)), near(u, cx(t))
            port(tid, "bot", e, "x1", wt, cx(u))
            port(uid, "top", e, "x2", wu, cx(t))
        else:
            e["kind"] = "skip"
            between = [g for g in G.values() if t["row"] < g["row"] < u["row"]]
            cands = [LC, RC] + [g["x"] + g["w"] + row_gap[g["row"]] / 2 for g in between if g["x"] + g["w"] < W - right - 1]
            free = [c for c in cands if all(not (g["x"] - 5 < c < g["x"] + g["w"] + 5) for g in between)]
            e["c"] = min(free, key=lambda c: abs(c - cx(t)) + abs(c - cx(u)))
            port(tid, "bot", e, "x1", near(t, e["c"]), e["c"])
            port(uid, "top", e, "x2", near(u, e["c"]), e["c"])

    # Edges that share a corridor run side by side.
    shared = {}
    for e in E:
        if e["kind"] == "skip":
            shared.setdefault(round(e["c"]), []).append(e)
    for group in shared.values():
        for k, e in enumerate(group):
            e["c"] += (k - (len(group) - 1) / 2) * 9

    # 3. Give every port its x: as close to what it asked for as the neighbours allow.
    for (nid, side), items in ports.items():
        g = G[nid]
        lo, hi = g["x"] + 16, g["x"] + g["w"] - 16
        if side == "top":  # keep arrowheads clear of the layer name
            lo = min(max(lo, zone_end(g)), hi)
        items.sort(key=lambda it: (it[0], it[1]))
        step = min(22, (hi - lo) / max(1, len(items) - 1))
        xs = [clamp(it[0], lo, hi) for it in items]
        for i in range(1, len(xs)):
            xs[i] = max(xs[i], xs[i - 1] + step)
        if xs[-1] > hi:
            xs[-1] = hi
            for i in range(len(xs) - 2, -1, -1):
                xs[i] = min(xs[i], xs[i + 1] - step)
        for (_, _, e, key), x in zip(items, xs):
            e[key] = x
    for e in E:  # remove tiny jogs where one end is free to move
        if e["kind"] == "adj" and 0 < abs(e["x1"] - e["x2"]) < 14:
            t, u = e["t"], e["u"]
            if len(ports[(e["uid"], "top")]) == 1 and u["x"] + 16 <= e["x1"] <= u["x"] + u["w"] - 16:
                e["x2"] = e["x1"]
            elif len(ports[(e["tid"], "bot")]) == 1 and t["x"] + 16 <= e["x2"] <= t["x"] + t["w"] - 16:
                e["x1"] = e["x2"]

    # 4. Lanes: horizontal runs between two layers never share a line, labels never overlap.
    segs = {}

    def seg(gi, xa, xb, e, key, label):
        e[key] = None
        if abs(xa - xb) < 0.5 and not label:
            return  # a straight vertical line needs no lane
        mid, lw = (xa + xb) / 2, label_w(label)
        segs.setdefault(gi, []).append((min(xa, xb, mid - lw / 2) - 8, max(xa, xb, mid + lw / 2) + 8, e, key))

    for e in E:
        if e["kind"] == "adj":
            seg(e["t"]["row"], e["x1"], e["x2"], e, "ly", e["label"])
        elif e["kind"] == "skip":  # the label sits on the run next to the source
            seg(e["t"]["row"], e["x1"], e["c"], e, "ly", None if e["up"] else e["label"])
            seg(e["u"]["row"] - 1, e["c"], e["x2"], e, "ly2", e["label"] if e["up"] else None)
        elif e["kind"] == "loop":
            seg(e["gap"], e["xa"], e["xb"], e, "ly", e["label"])
    lanes = [0] * nrows
    for gi, items in segs.items():
        ends = []
        for start, end, e, key in sorted(items, key=lambda s: s[0]):
            for k, taken in enumerate(ends):
                if taken <= start:
                    break
            else:
                k = len(ends)
                ends.append(0)
            ends[k] = end
            e[key] = k
        lanes[gi] = len(ends)

    # 5. Top to bottom: layer band, then the space for its outgoing lanes.
    y, bands, gap_top = 6, [], []
    for ri, (name, nodes) in enumerate(rows):
        top_pad = 28 if name else 12
        h = G[nodes[0]["id"]]["h"]
        bands.append((y, top_pad + h + 12, name))
        for nd in nodes:
            G[nd["id"]]["y"] = y + top_pad
        y += top_pad + h + 12
        gap_top.append(y)
        if ri < nrows - 1:
            y += 36 + (lanes[ri] - 1) * 22 if lanes[ri] else 26

    def lane_y(gi, k):
        return gap_top[gi] + 18 + (k or 0) * 22

    # 6. Draw: bands, lines, blocks, then labels on top.
    out = ""
    for by, bh, name in bands:
        out += f'<rect class="band" x="0.5" y="{by:.1f}" width="{W - 1}" height="{bh:.1f}" rx="12"/>'
        if name:
            out += f'<text class="bl" x="{left}" y="{by + 18:.1f}">{esc(name.upper())}</text>'
    labels = ""
    for e in E:
        a, b = e["a"], e["b"]
        lab = None
        if e["kind"] == "side":
            ym = a["y"] + a["h"] / 2
            pts = [(a["x"] + a["w"], ym), (b["x"], ym)] if b["x"] > a["x"] else [(a["x"], ym), (b["x"] + b["w"], ym)]
            lab = ((pts[0][0] + pts[1][0]) / 2, ym - 14)
        elif e["kind"] == "loop":
            ly = lane_y(e["gap"], e["ly"])
            bottom = e["side"] == "bot"
            ya, yb = (a["y"] + a["h"], b["y"] + b["h"]) if bottom else (a["y"], b["y"])
            pts = [(e["xa"], ya), (e["xa"], ly), (e["xb"], ly), (e["xb"], yb)]
            lab = ((e["xa"] + e["xb"]) / 2, ly)
        else:
            t, u = e["t"], e["u"]
            y1, y2 = t["y"] + t["h"], u["y"]
            if e["kind"] == "adj":
                ly = lane_y(t["row"], e["ly"])
                pts = [(e["x1"], y1), (e["x1"], ly), (e["x2"], ly), (e["x2"], y2)]
                lab = ((e["x1"] + e["x2"]) / 2, ly)
            else:
                la, lb = lane_y(t["row"], e["ly"]), lane_y(u["row"] - 1, e["ly2"])
                pts = [(e["x1"], y1), (e["x1"], la), (e["c"], la), (e["c"], lb), (e["x2"], lb), (e["x2"], y2)]
                lab = ((e["c"] + e["x2"]) / 2, lb) if e["up"] else ((e["x1"] + e["c"]) / 2, la)
            if e["up"]:
                pts.reverse()
        out += rpath(pts, e["dashed"])
        if e["label"] and lab:
            labels += pill(lab[0], lab[1], e["label"])
    for g in G.values():
        out += draw_node(g["n"], g["x"], g["y"], g["w"], g["h"])
    return svg(y + 6, arch.get("caption", "Architecture"), out + labels)


# --- Flow figure ------------------------------------------------------------------------


def flow(fl):
    per = fl.get("per_row", 3)
    pad, gap, vgap = 14, 40, 46
    w = (W - 2 * pad - gap * (per - 1)) / per
    cells = []  # one per step: [(node, badge)], more than one when the step is parallel
    for i, st in enumerate(fl["steps"], 1):
        if isinstance(st, list):
            cells.append([(g, f"{i}{chr(97 + k)}") for k, g in enumerate(st)])
        else:
            cells.append([(st, str(i))])
    out, y, prev = "", 14, None
    for r in range(0, len(cells), per):
        row = cells[r:r + per]
        heights = []
        for cell in row:
            if len(cell) > 1:  # frame: 22 for its label, 12 between branches, 12 below
                heights.append(sum(node_h(g, w - 20) for g, _ in cell) + 12 * (len(cell) - 1) + 34)
            else:
                heights.append(node_h(cell[0][0], w))
        rh = max(heights)
        mid = y + rh / 2
        for i, (cell, ch) in enumerate(zip(row, heights)):
            x, top = pad + i * (w + gap), mid - ch / 2
            if i > 0:
                out += rpath([(x - gap + 3, mid), (x - 3, mid)])
            elif prev:  # wrap: from under the last block of the row above
                px, pbottom = prev
                turn = y - vgap / 2
                out += rpath([(px + w / 2, pbottom + 3), (px + w / 2, turn), (x + w / 2, turn), (x + w / 2, top - 3)])
            if len(cell) > 1:
                out += f'<rect class="grp" x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" height="{ch:.1f}" rx="11"/>'
                out += f'<text class="gl" x="{x + w - 12:.1f}" y="{top + 15:.1f}" text-anchor="end">IN PARALLEL</text>'
                gy = top + 22
                for g, badge in cell:
                    h = node_h(g, w - 20)
                    out += draw_node(g, x + 10, gy, w - 20, h, badge)
                    gy += h + 12
            else:
                out += draw_node(cell[0][0], x, top, w, ch, cell[0][1])
            last = (x, top + ch)
        prev = last
        y += rh + vgap
    return svg(y - vgap + 8, fl.get("caption", fl["heading"]), out)


# --- Data-model figure ------------------------------------------------------------------


def model_rows(m):
    return [r["nodes"] if isinstance(r, dict) else r for r in m.get("rows", [])]


def model(m):
    """Entities and their relations: laid out and routed like the architecture figure."""
    for row in model_rows(m):
        for nd in row:
            nd.setdefault("kind", "entity")
    edges = [{"from": r["from"], "to": r["to"], "dashed": r.get("dashed", False),
              "label": " · ".join(x for x in (r.get("card"), r.get("label")) if x)} for r in m.get("relations", [])]
    return architecture({"rows": m["rows"], "layers": m.get("layers", []), "edges": edges,
                         "caption": m.get("caption", m["heading"])}, max_w=300)


# --- Page -------------------------------------------------------------------------------

LIGHT = {"bg": "#f5f4ef", "panel": "#ffffff", "band": "#f6f5f0", "fg": "#1c212b", "mut": "#5c6371", "line": "#dcdbd2",
         "edge": "#4f5666",
         "web": "#e6efff", "cli": "#edecf9", "api": "#fff1d6", "mod": "#e5f4e4", "db": "#fce6e4", "ml": "#f2e8fb",
         "ext": "#ededed", "oth": "#f2f1ea", "ent": "#dff3f0", "ent-a": "#1f8a80",
         "web-a": "#3b6fd4", "cli-a": "#6a5fc0", "api-a": "#c2850f", "mod-a": "#3a8f4e", "db-a": "#c9534a",
         "ml-a": "#9455c8", "ext-a": "#767c88", "oth-a": "#8a8f80"}
DARK = {"bg": "#121418", "panel": "#191c22", "band": "#1f232a", "fg": "#e7e9ee", "mut": "#9fa6b5", "line": "#323742",
        "edge": "#a3abbb",
        "web": "#1c2f4d", "cli": "#27253d", "api": "#40321a", "mod": "#1c3320", "db": "#40211f", "ml": "#32224a",
        "ext": "#2c2f36", "oth": "#25272c", "ent": "#17343a", "ent-a": "#4fc4b8",
        "web-a": "#6ea0ff", "cli-a": "#9a8ff0", "api-a": "#e6ad3c", "mod-a": "#62c077", "db-a": "#f0766c",
        "ml-a": "#bf86f0", "ext-a": "#9aa1ad", "oth-a": "#8f958a"}


def tokens(t):
    return ";".join(f"--{k}:{v}" for k, v in t.items())


CSS = (f":root{{color-scheme:light dark;{tokens(LIGHT)}}}"
       f'@media(prefers-color-scheme:dark){{:root:not([data-theme="light"]){{{tokens(DARK)}}}}}'
       f':root[data-theme="dark"]{{{tokens(DARK)}}}'
       + "".join(f".k-{k}{{fill:var(--{k});stroke:var(--{k}-a)}}.a-{k}{{fill:var(--{k}-a)}}" for k in sorted(set(KINDS.values())))
       + """
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,system-ui,"Segoe UI",sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:26px;line-height:1.2;margin:0 0 6px;letter-spacing:-.01em}
h2{font-size:18px;line-height:1.3;margin:0 0 4px}
.lead{color:var(--mut);margin:0;max-width:70ch}
.eyebrow{font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:0 0 6px}
.tabs{display:flex;gap:4px;margin:22px 0 0;border-bottom:1px solid var(--line)}
.tabs button{appearance:none;border:0;background:none;color:var(--mut);font:600 14px -apple-system,system-ui,sans-serif;
padding:9px 14px;margin-bottom:-1px;border-bottom:2px solid transparent;cursor:pointer}
.tabs button:hover{color:var(--fg)}
.tabs button[aria-selected="true"]{color:var(--fg);border-bottom-color:var(--fg)}
.tabs button span{font-weight:400;color:var(--mut);margin-left:6px}
.js .tab[hidden]{display:none}
.tab>h2{margin:36px 0 0}
.js .tab>h2{display:none}
.intro{color:var(--mut);font-size:14px;margin:18px 0 0;max-width:80ch}
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 0}
.toc a{display:inline-flex;align-items:center;gap:7px;padding:5px 12px 5px 6px;border:1px solid var(--line);border-radius:999px;
background:var(--panel);color:var(--fg);text-decoration:none;font-size:13px}
.toc a:hover{border-color:var(--edge)}
.toc b{display:inline-grid;place-items:center;min-width:20px;height:20px;border-radius:10px;background:var(--fg);color:var(--panel);font-size:11px}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--mut);margin:16px 0 0}
.legend i{display:inline-block;width:11px;height:11px;border-radius:3px;vertical-align:-1px;margin-right:6px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px 22px 18px;margin:20px 0 0;scroll-margin-top:12px}
.sep{margin:36px 0 -4px}
figure{margin:0}
figcaption{color:var(--mut);font-size:14px;margin:0 0 16px;max-width:80ch}
.scroll{overflow-x:auto}
svg{display:block;width:100%;min-width:760px;height:auto;color:var(--edge)}
.b{stroke-width:1.1;stroke-opacity:.55}
.b.main{stroke-width:2.2;stroke-opacity:1}
.hr{stroke:var(--fg);stroke-opacity:.16}
.fd{font:11.5px ui-monospace,SFMono-Regular,Menlo,monospace;fill:var(--fg)}
.fd .n{font-weight:600}.fd .ty{fill-opacity:.62}
.mt{font:700 9px -apple-system,system-ui,sans-serif;letter-spacing:.08em;fill:var(--panel)}
.band{fill:var(--band);stroke:var(--line)}
.bl{font:600 10.5px -apple-system,system-ui,sans-serif;letter-spacing:.09em;fill:var(--mut)}
.t{font:600 13px -apple-system,system-ui,sans-serif;fill:var(--fg)}
.f{font:11.5px ui-monospace,SFMono-Regular,Menlo,monospace;fill:var(--fg)}
.f .p{fill-opacity:.72}.f .y{font-weight:600}
.s{font:12px -apple-system,system-ui,sans-serif;fill:var(--mut)}
.a{fill:none;stroke:currentColor;stroke-width:1.5}.a.d{stroke-dasharray:5 4}
.pl{fill:var(--panel);stroke:var(--line)}
.l{font:11px -apple-system,system-ui,sans-serif;fill:var(--fg)}
.bd{fill:var(--fg);stroke:var(--panel);stroke-width:2}
.bt{font:700 10.5px -apple-system,system-ui,sans-serif;fill:var(--panel)}
.grp{fill:none;stroke:var(--edge);stroke-opacity:.6;stroke-dasharray:4 4}
.gl{font:600 9.5px -apple-system,system-ui,sans-serif;letter-spacing:.09em;fill:var(--mut)}
@media(max-width:600px){.card{padding:16px 14px}h1{font-size:22px}}""")
LEGEND = [("ui", "UI / client"), ("cli", "command line"), ("api", "API / route"), ("logic", "logic / module"),
          ("data", "data store"), ("model", "model"), ("external", "external service"),
          ("entity", "stored entity"), ("dto", "API payload"), ("other", "other")]


def arch_nodes(a):
    for row in a.get("rows", []):
        yield from (row["nodes"] if isinstance(row, dict) else row)


def short(heading):
    return heading.split(":")[0].strip() if ":" in heading else heading


SCRIPT = """(function(){
var d=document,tabs=[].slice.call(d.querySelectorAll('.tab')),btns=[].slice.call(d.querySelectorAll('.tabs button'));
if(!btns.length)return;d.documentElement.classList.add('js');
function show(id){tabs.forEach(function(t){t.hidden=t.id!==id});
btns.forEach(function(b){b.setAttribute('aria-selected',b.dataset.tab===id?'true':'false')})}
function route(){var h=location.hash.slice(1)||(location.search.match(/[?&]tab=([\\w-]+)/)||[])[1],el=h&&d.getElementById(h),t=el&&el.closest('.tab');
show(t?t.id:tabs[0].id);if(el&&el!==t)el.scrollIntoView();else window.scrollTo(0,0)}
btns.forEach(function(b){b.addEventListener('click',function(){history.replaceState(null,'','#'+b.dataset.tab);show(b.dataset.tab)})});
window.addEventListener('hashchange',route);route()})();"""


def main(spec_path, out_path, svg_dir=None):
    spec = json.load(open(spec_path))
    flows = spec.get("flows", [])
    data = spec.get("data", {})
    models = data.get("models", [])
    # One tab per group: (tab id, tab label, intro line, nodes for the legend, figures).
    # A figure is (eyebrow, jump-bar label, heading, caption, svg).
    groups = []
    if "architecture" in spec:
        a = spec["architecture"]
        groups.append(("tab-arch", "Architecture", "", list(arch_nodes(a)),
                       [("Architecture", "Architecture", a["heading"], a.get("caption", ""), architecture(a))]))
    if flows:
        nodes = [n for fl in flows for st in fl["steps"] for n in (st if isinstance(st, list) else [st])]
        groups.append(("tab-flows", "Flows", "One path through the code per figure.", nodes,
                       [(f"Flow {i} of {len(flows)}", fl.get("short") or short(fl["heading"]), fl["heading"],
                         fl.get("caption", ""), flow(fl)) for i, fl in enumerate(flows, 1)]))
    if data:
        figs, nodes = [], []
        if "stores" in data:
            st = data["stores"]
            figs.append(("Data stores", "Stores", st["heading"], st.get("caption", ""), architecture(st)))
            nodes += list(arch_nodes(st))
        for i, m in enumerate(models, 1):
            eyebrow = f"Data model {i} of {len(models)}" + (f' · {m["store"]}' if m.get("store") else "")
            figs.append((eyebrow, m.get("short") or short(m["heading"]), m["heading"], m.get("caption", ""), model(m)))
            nodes += list(arch_nodes(m))
        groups.append(("tab-data", "Data models", data.get("intro", "Where the data lives, the main entities, and how they relate."),
                       nodes, figs))

    body = f'<header><h1>{esc(spec["title"])}</h1><p class="lead">{esc(spec.get("subtitle", ""))}</p>'
    if len(groups) > 1:
        body += '<div class="tabs" role="tablist">' + "".join(
            f'<button role="tab" data-tab="{tid}">{esc(label)}' + (f"<span>{len(figs)}</span>" if len(figs) > 1 else "") + "</button>"
            for tid, label, _, _, figs in groups) + "</div>"
    body += "</header>"
    n = 0
    for tid, label, intro, nodes, figs in groups:
        body += f'<div class="tab" id="{tid}" role="tabpanel">'
        if len(groups) > 1:
            body += f"<h2>{esc(label)}</h2>"  # shown only when scripts are off and every tab is visible
        if intro:
            body += f'<p class="intro">{esc(intro)}</p>'
        if len(figs) > 1:
            body += '<nav class="toc" aria-label="Figures">' + "".join(
                f'<a href="#fig-{n + k}"><b>{n + k}</b>{esc(f[1])}</a>' for k, f in enumerate(figs, 1)) + "</nav>"
        if spec.get("legend", True):
            used = {nd.get("kind", "other") if nd.get("kind") in KINDS else "other" for nd in nodes}
            body += '<div class="legend">' + "".join(
                f'<span><i style="background:var(--{KINDS[k]}-a)"></i>{t}</span>' for k, t in LEGEND if k in used)
            if any(nd.get("main") for nd in nodes):
                body += '<span><i style="background:none;border:2px solid var(--fg)"></i>main entity</span>'
            body += "</div>"
        for eyebrow, _, heading, caption, drawing in figs:
            n += 1
            body += (f'<section class="card" id="fig-{n}"><p class="eyebrow">{esc(eyebrow)}</p><h2>{esc(heading)}</h2>'
                     f'<figure><figcaption>{esc(caption)}</figcaption><div class="scroll">{drawing}</div></figure></section>')
        body += "</div>"
    blurb = spec.get("search_blurb", "Architecture, code-flow and data-model diagrams of a software project, with the source file behind every block.")
    doc = ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>{esc(spec.get("name") or spec["title"])}</title>'
           f'<meta name="claude:search" content="{esc(blurb)}">'
           f"<style>{CSS}</style></head><body><main>{body}</main><script>{SCRIPT}</script></body></html>")
    open(out_path, "w").write(doc)
    if svg_dir:
        import os
        os.makedirs(svg_dir, exist_ok=True)
        k = 0
        for *_, figs in groups:
            for fig in figs:
                k += 1
                head, rest = fig[4].split(">", 1)
                open(os.path.join(svg_dir, f"fig-{k}.svg"), "w").write(
                    f'{head} xmlns="http://www.w3.org/2000/svg"><style>{CSS}svg{{min-width:0}}</style>'
                    f'<rect width="100%" height="100%" fill="var(--panel)"/>{rest}')


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
