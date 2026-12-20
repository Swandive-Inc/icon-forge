#!/usr/bin/env python3
"""Search, compose, review and export small outline icons."""
import argparse
import copy
import ctypes as ct
import difflib
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

LIB = Path(__file__).resolve().parents[1] / "vendor/lucide"
NS = "http://www.w3.org/2000/svg"
STYLES = ("line", "duotone", "solid", "solid-duotone")
STYLE = {"viewBox": "0 0 24 24", "fill": "none", "stroke": "currentColor",
         "stroke-width": "2", "stroke-linecap": "round", "stroke-linejoin": "round"}
CREDIT = "Includes Lucide geometry (ISC). See LUCIDE-LICENSE.txt for attribution and Feather MIT terms."
SHAPES = {"circle": "cx cy r", "line": "x1 y1 x2 y2", "rect": "x y width height rx",
          "ellipse": "cx cy rx ry"}
NUMBER = r"[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?"
KIND = {"icon", "arc", "path", "polygon", "polyline", "circle", "rect", "line"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return path.read_text(encoding="utf-8")


def library():
    return json.loads(read(LIB / "icon-nodes.json"))


def words(value):
    return re.findall(r"[a-z0-9]+", value.lower())


def search(args):
    query = words(" ".join(args.words))
    require(query and args.limit > 0, "provide search words and a positive limit")
    tags = json.loads(read(LIB / "tags.json"))
    names = {name: words(name) for name in library()}
    keywords = {name: words(" ".join(tags.get(name, []))) for name in names}
    vocabulary = {w for group in (*names.values(), *keywords.values()) for w in group}
    terms = {}
    for word in dict.fromkeys(query):
        variants = {word}
        if len(word) >= 4:
            variants.update(word + suffix for suffix in ("ed", "es", "s", "ing"))
        weight = 1
        if word not in vocabulary:
            variants.update(difflib.get_close_matches(word, vocabulary, 3, cutoff=.85))
            weight = .75
        count = sum(not variants.isdisjoint(group) for group in keywords.values())
        terms[word] = variants, weight, 40 * math.log(len(names) / max(count, 1))
    hits = []
    for name, tokens in names.items():
        labels = tags.get(name, [])
        score = 300 if tokens == query else 0
        matches = 0
        relevant = set()
        for word, (variants, weight, rarity) in terms.items():
            if not variants.isdisjoint(tokens):
                score += weight * (360 if name == word else 330)
            elif not variants.isdisjoint(keywords[name]):
                # Earlier tags generally describe the icon more directly.
                rank = next(i for i, label in enumerate(labels) if not variants.isdisjoint(words(label)))
                score += weight * (40 + rarity + 40 / (1 + rank))
            else:
                continue
            relevant.update(variants)
            matches += 1
        if score:
            labels.sort(key=lambda label: not relevant.intersection(words(label)))
            hits.append((score + matches ** 2 * 60, len(tokens), name, labels))
    hits.sort(key=lambda hit: (-hit[0], *hit[1:3]))
    for score, _, name, labels in hits[:args.limit]:
        if score < .4 * hits[0][0]:
            break
        print(name + ("  " + ", ".join(labels[:5]) if labels else ""))
    if not hits:
        print("No matches")


def fmt(n):
    require(type(n) in (int, float) and math.isfinite(n), "expected a finite number")
    return f"{n:.12g}"


def vector(values, size):
    require(isinstance(values, list) and len(values) == size, f"expected {size} numbers")
    return list(map(fmt, values))


def arc(data):
    keys = "cx cy r start end".split()
    require(isinstance(data, dict) and set(data) == set(keys), "arc needs cx, cy, r, start, end")
    x, y, r, start, end = [data[k] for k in keys]
    vector([x, y, r, start, end], 5)
    delta = end - start
    require(r > 0 and 0 < abs(delta) <= 360, "invalid arc radius or sweep")

    def point(angle):
        t = math.radians(angle)
        return f"{fmt(x + r*math.cos(t))} {fmt(y + r*math.sin(t))}"

    command = f"A{fmt(r)} {fmt(r)} 0 {int(180 < abs(delta) < 360)} {int(delta > 0)} "
    mid = command + point(start + delta/2) if abs(delta) == 360 else ""
    return "M" + point(start) + mid + command + point(end)


def build(name, elements, credit=False):
    require(isinstance(name, str) and re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", name),
            "use a kebab-case icon name")
    require(isinstance(elements, list) and elements, "provide a nonempty elements array")
    root = ET.Element("svg", xmlns=NS, **STYLE)
    ET.SubElement(root, "title").text = name
    require(isinstance(credit, bool), "credit must be boolean")
    if credit or any(isinstance(item, dict) and "icon" in item for item in elements):
        root.append(ET.Comment(" " + CREDIT + " "))
    icons = None
    for item in elements:
        require(isinstance(item, dict) and len(KIND.intersection(item)) == 1,
                "each element needs one supported shape or icon")
        kind, = KIND.intersection(item)
        allowed = {kind, "stroke_width"}
        if kind == "icon":
            allowed.update(("translate", "scale"))
        require(not item.keys() - allowed, f"unexpected field for {kind}")
        data = item[kind]
        width = item.get("stroke_width", 2)
        fmt(width)
        require(width > 0, "stroke_width must be positive")
        attrs = {"stroke-width": fmt(width)} if width != 2 else {}
        if kind == "icon":
            if icons is None:
                icons = library()
            require(isinstance(data, str) and data in icons, f"unknown icon: {data}")
            scale = 1
            parent = root
            if attrs or "translate" in item or "scale" in item:
                scale = item.get("scale", 1)
                fmt(scale)
                require(scale > 0, "scale must be positive")
                x, y = vector(item.get("translate", [0, 0]), 2)
                parent = ET.SubElement(root, "g", transform=f"translate({x} {y}) scale({fmt(scale)})",
                                       **{"stroke-width": fmt(width / scale)})
            for tag, attributes in icons[data]:
                if "stroke-width" in attributes:
                    adjusted = float(attributes["stroke-width"]) * width / 2 / scale
                    attributes = attributes | {"stroke-width": fmt(adjusted)}
                ET.SubElement(parent, tag, attributes)
        elif kind in SHAPES:
            keys = SHAPES[kind].split()
            attrs.update(zip(keys, vector(data, len(keys))))
            ET.SubElement(root, kind, attrs)
        elif kind in ("path", "arc"):
            d = arc(data) if kind == "arc" else data
            require(isinstance(d, str) and d.strip(), "expected path data")
            list(path_points(d))
            ET.SubElement(root, "path", d=d, **attrs)
        else:
            require(isinstance(data, list) and len(data) >= (3 if kind == "polygon" else 2),
                    f"too few points for {kind}")
            points = " ".join(",".join(vector(p, 2)) for p in data)
            ET.SubElement(root, kind, points=points, **attrs)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode") + "\n"


def show(name):
    return build(name, [{"icon": name}])


def write(path, content, force=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if force else "x", encoding="utf-8") as output:
        output.write(content)
    print(f"Wrote {path}")


def compose(args):
    spec = json.loads(read(args.spec))
    require(isinstance(spec, dict), "expected a JSON object")
    svg = build(args.name or spec.get("name"), spec.get("elements"), spec.get("credit", False))
    write(args.out, styled(svg, args.style, args.spec), args.force)


def numbers(value):
    return [float(n) for n in re.findall(NUMBER, value)]


def arc_extrema(start, end, rx, ry, rotation, large, sweep, sample=False):
    """Convert SVG endpoints to a unit circle and test the ellipse's x/y extrema."""
    require(large in (0, 1) and sweep in (0, 1), "invalid arc flags")
    if start == end or not rx or not ry:
        return
    rx, ry = abs(rx), abs(ry)
    angle = math.radians(rotation)
    axis = complex(math.cos(angle), math.sin(angle))
    half = (start - end) / (2 * axis)
    # SVG expands undersized radii until the endpoints fit.
    factor = max(1, math.hypot(half.real / rx, half.imag / ry))
    rx, ry = rx * factor, ry * factor
    chord = complex(half.real / rx, half.imag / ry)
    length = abs(chord)
    require(length > 0, "invalid arc dimensions")
    offset = chord / length * math.sqrt(max(0, 1 - length**2))
    center = offset * (1j if large == sweep else -1j)
    a, b = chord - center, -chord - center

    def distance(v):
        relative = v / a
        return (math.atan2(relative.imag, relative.real) * (1 if sweep else -1)) % math.tau

    if sample:
        extent = distance(b) * (1 if sweep else -1)
        for i in range(1, 33):
            theta = extent * i / 33
            p = center + a * complex(math.cos(theta), math.sin(theta))
            point = (start + end)/2 + axis * complex(rx * p.real, ry * p.imag)
            yield point.real, point.imag
        return

    for t in (math.atan2(-ry * axis.imag, rx * axis.real),
              math.atan2(ry * axis.real, rx * axis.imag)):
        for theta in (t, t + math.pi):
            v = complex(math.cos(theta), math.sin(theta))
            if distance(v) <= distance(b):
                p = center + v
                point = (start + end)/2 + axis * complex(rx * p.real, ry * p.imag)
                yield point.real, point.imag


def path_points(d, sample=False):
    """Follow absolute and relative segments, sampling Beziers and checking arc extrema."""
    tokens = re.findall(NUMBER + "|[a-zA-Z]", d)
    require(tokens and tokens[0] in ("M", "m"), "path must start with M")
    lengths = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)
    pos = start = control = 0j
    i, cmd, previous = 0, "", ""
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        op = cmd.upper()
        require(op in lengths, "invalid path command")
        n = lengths[op]
        values = list(map(float, tokens[i:i+n]))
        require(len(values) == n, f"incomplete path command {cmd}")
        i += n
        base = pos if cmd.islower() else 0j
        if op == "Z":
            pos, cmd = start, ""
        elif op == "H":
            pos = complex(base.real + values[0], pos.imag)
        elif op == "V":
            pos = complex(pos.real, base.imag + values[0])
        else:
            end = base + complex(*values[-2:])
            if op == "M":
                start, cmd = end, ("l" if cmd == "m" else "L")
            if op == "A":
                yield from arc_extrema(pos, end, *values[:5], sample=sample)
            if op in "CSQT":
                controls = [base + complex(*values[j:j+2]) for j in range(0, n-2, 2)]
                if op in "ST":
                    reflect = previous in (("C", "S") if op == "S" else ("Q", "T"))
                    controls.insert(0, 2*pos-control if reflect else pos)
                control = controls[-1]
                for step in range(1, 12):
                    t = step / 12
                    row = [pos, *controls, end]
                    while len(row) > 1:
                        row = [a*(1-t)+b*t for a, b in zip(row, row[1:])]
                    yield row[0].real, row[0].imag
            pos = end
        yield pos.real, pos.imag
        previous = op


def points(node):
    tag = node.tag
    if tag == "path":
        yield from path_points(node.get("d", ""))
    elif tag in ("polyline", "polygon"):
        v = numbers(node.get("points", ""))
        yield from zip(v[::2], v[1::2])
    elif tag in SHAPES:
        v = [float(node.get(k, 0)) for k in SHAPES[tag].split()]
        x, y = v[:2]
        if tag == "line":
            yield x, y
            yield tuple(v[2:])
        elif tag == "rect":
            yield x, y
            yield x+v[2], y+v[3]
        else:
            yield x-v[2], y-v[-1]
            yield x+v[2], y+v[-1]


def parse(svg):
    root = ET.fromstring(svg, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    for node in root.iter():
        if isinstance(node.tag, str):
            node.tag = node.tag.removeprefix("{" + NS + "}")
    require(root.tag == "svg", "expected an SVG root")
    return root


def contour(node):
    """Sample only for classification. Preserve the original curves for painting."""
    if node.tag == "path":
        d = node.get("d", "")
        pts = list(path_points(d, sample=True))
        require(len(pts) > 1, "path has no drawing segments")
        closed = d.rstrip().lower().endswith("z") or math.dist(pts[0], pts[-1]) < .01
    elif node.tag in ("circle", "ellipse"):
        x, y, rx, *rest = [float(node.get(k, 0)) for k in SHAPES[node.tag].split()]
        ry = rest[0] if rest else rx
        pts = [(x + rx*math.cos(i*math.tau/64), y + ry*math.sin(i*math.tau/64)) for i in range(64)]
        closed = True
    elif node.tag == "rect":
        (x, y), (u, v) = points(node)
        pts = [(x, y), (u, y), (u, v), (x, v)]
        closed = True
    else:
        pts = list(points(node))
        closed = node.tag == "polygon"
    require(pts, "empty geometry")
    return pts, closed


def inside(point, polygon):
    x, y = point
    odd = False
    for (a, b), (c, d) in zip(polygon, polygon[1:] + polygon[:1]):
        if (b > y) != (d > y) and x < (c-a)*(y-b)/(d-b)+a:
            odd = not odd
    return odd


def enclosed_area(pts):
    return abs(sum(a*d-b*c for (a,b),(c,d) in zip(pts, pts[1:]+pts[:1])))/2


def artwork(root):
    def visit(node, scale=1, x=0, y=0, width=2):
        if node.tag in (ET.Comment, "title", "desc"):
            return
        require(node.get("stroke", "currentColor") == "currentColor" and
                node.get("fill", "none") in ("none", "currentColor") and
                not any("opacity" in key or "dash" in key for key in node.attrib),
                "style conversion needs plain currentColor line artwork")
        width = float(node.get("stroke-width", str(width)).removesuffix("px"))
        require(width > 0, "style conversion needs positive stroke widths")
        transform = node.get("transform", "")
        require(not re.sub(r"\w+\s*\([^)]*\)", "", transform).strip(" ,"), "invalid transform")
        for op, raw in re.findall(r"(\w+)\s*\(([^)]*)\)", transform):
            v = numbers(raw)
            require(len(v) in (1, 2), "invalid transform")
            if op == "translate":
                x += scale*v[0]
                y += scale*(v[1] if len(v) > 1 else 0)
            else:
                require(op == "scale" and v[0] == v[-1] and v[0] > 0,
                        "styling supports translate and positive uniform scale only")
                scale *= v[0]
        if node.tag in ("svg", "g"):
            require(node.get("fill", "none") == "none" and (node is root or node.tag == "g"),
                    "nested SVGs and filled groups cannot be converted")
            for child in node:
                yield from visit(child, scale, x, y, width)
        else:
            pts, closed = contour(node)
            require(closed or node.get("fill", "none") == "none", "cannot style a filled open path")
            pts = [(x+scale*a, y+scale*b) for a, b in pts]
            # Include edge interiors so a line crossing a silhouette is detectable.
            samples = []
            for p, q in zip(pts, pts[1:] + ([pts[0]] if closed else [])):
                steps = min(24, max(1, math.ceil(math.dist(p, q)*2)))
                for i in range(steps):
                    t = i / steps
                    samples.append((p[0]*(1-t)+q[0]*t, p[1]*(1-t)+q[1]*t))
            samples.append(pts[-1])
            yield node, width, pts, samples, closed and enclosed_area(pts) > .01
    return list(visit(root))


def infer_body(shapes):
    """Recognize a dominant outline interrupted for a separate mark.

    SVG fill implicitly joins the endpoints, leaving the stroke open.
    Measure the same closing segment in transformed coordinates.
    """
    # Only consider the largest contour, so interior accents stay open.
    i = max(range(len(shapes)), key=lambda j: enclosed_area(shapes[j][2]))
    node, width, pts, samples, closed = shapes[i]
    if not closed and node.tag in ("path", "polyline") and len(pts) >= 3:
        gap = math.dist(pts[0], pts[-1])
        perimeter = gap + sum(map(math.dist, pts, pts[1:]))
        area = enclosed_area(pts)
        xs, ys = zip(*(p for _, _, points, _, _ in shapes for p in points))
        box = (max(xs)-min(xs)) * (max(ys)-min(ys))
        # Reject thin arcs, zigzags and small interior marks. A lone broad
        # arc (e.g. a loading indicator) needs a much smaller gap.
        limit = .06 if len(shapes) == 1 else .20
        if (area <= .01 or area < .4*box or gap > limit*perimeter
                or 4*math.pi*area < .60*perimeter**2):
            return None
        shapes[i] = node, width, pts, samples, True
        return node
    return None


def styled(svg, mode, source):
    if mode == "line":
        return svg
    root = safe_tree(svg)
    if root.get("data-icon-style") == mode:
        return svg
    require(not root.get("data-icon-style") and root.find("mask") is None,
            f"{source}: start from the original line SVG to change styles")
    errors, _ = inspect_svg(root)
    require(not errors, ", ".join(sorted(errors)))
    require(root.get("fill") == "none" and root.get("stroke") == "currentColor",
            f"{source}: expected fill=none and stroke=currentColor on the line SVG")
    shapes = artwork(root)
    require(shapes, "no drawable geometry")

    def warn(message):
        print(f"warning: {source} ({mode}): {message}", file=sys.stderr)

    compound = any(len(re.findall("[Mm]", d)) > 1 or re.search("[Zz].", d.strip(), re.S)
                   for d in (path.get("d", "") for path in root.iter("path")))
    inferred = None if compound else infer_body(shapes)
    bodies = set()
    details = set()
    overlap = False
    for node, _, _, samples, closed in shapes:
        depth = 0
        for other, _, boundary, _, fillable in shapes:
            if other is node or not fillable:
                continue
            # Ignore the two endpoints of an open stroke. Pins and ticks
            # often terminate exactly on a contour.
            probes = samples if closed else samples[1:-1] or samples
            hits = sum(inside(p, boundary) for p in probes)
            if hits >= .9*len(probes):
                depth += 1
                details.add(node)
            elif hits > .1*len(probes):
                overlap = True
        if depth > 1:
            overlap = True
        if closed and node not in details:
            bodies.add(node)
    if len(shapes) >= 10:
        warn("dense geometry, inspect spacing at 16px")
    if compound:
        warn("compound path, cannot safely fill, using strokes only")
        bodies.clear()
    elif overlap:
        warn("overlapping contours or crossing strokes, cannot safely fill, using strokes only")
        bodies.clear()
    elif not bodies:
        warn("no closed area or suitable outline to fill, using strokes only")
    else:
        if inferred in bodies:
            warn("filling across a gap in the main outline, inspect the edge")
        if any(not closed and node not in details for node, _, _, _, closed in shapes):
            warn("open exterior marks kept as strokes without fill")

    root.set("xmlns", NS)
    root.set("data-icon-style", mode)
    solid = mode.startswith("solid")
    accents = {node for node, _, _, _, closed in shapes
               if inferred in bodies and not closed and node not in details}
    knockout = mode == "solid" and bool(bodies and (details or accents))
    if knockout:
        # Paint the whole icon into one luminance mask. Black removes ink on
        # any surface, including a gradient. Keep transforms on their groups.
        key = "forge-" + hashlib.sha256(svg.encode()).hexdigest()[:16]
        mask = ET.SubElement(root, "mask", id=key)
        for child in list(root):
            if child is not mask and child.tag not in ("title", "desc", ET.Comment):
                root.remove(child)
                mask.append(child)
        ET.SubElement(root, "rect", width="24", height="24", stroke="none",
                      fill="currentColor", mask=f"url(#{key})")
        # Some library parts put details before their enclosing shape.
        for parent in mask.iter():
            parent[:] = sorted(parent, key=lambda child: any(n in details or n in accents
                                                            for n in child.iter()))

    for node, width, _, _, closed in shapes:
        color = ("black" if node in details else "white") if knockout else "currentColor"
        node.set("stroke", color)
        if node.get("fill") == "currentColor":
            node.set("fill", color)
        if node in bodies:
            node.set("fill", color)
            if solid:
                node.set("stroke-width", fmt(width*.6))
                if mode == "solid-duotone":
                    if len(bodies) == len(shapes):
                        node.set("fill-opacity", ".56")
                    else:
                        node.set("opacity", ".46")
            else:
                node.set("fill-opacity", ".34")
        elif bodies:
            if solid and node in details and closed:
                node.set("fill", color)
                node.set("stroke-width", fmt(width*.35))
            elif solid and node not in details:
                node.set("stroke-width", fmt(width*1.2))
                if knockout and node in accents:
                    # Clear space where the implicit fill meets a badge.
                    # Draw in the same group to retain stroke compensation.
                    parent = next(p for p in mask.iter() if node in p)
                    clearance = copy.deepcopy(node)
                    clearance.set("stroke", "black")
                    clearance.set("stroke-width", fmt(width*2.4))
                    parent.insert(list(parent).index(node), clearance)
        elif solid:
            node.set("stroke-width", fmt(width*1.35))
    if not bodies and mode != "solid":
        # Keep every core opaque. Composite a wider copy once so crossing
        # rims don't darken. Copy groups to retain transforms and local widths.
        rim = ET.Element("g", opacity=".24")
        copies = {}
        layers = [c for c in root if c.tag not in ("title", "desc", ET.Comment)]
        rim.extend(copy.deepcopy(layers, copies))
        for node, width, *_ in shapes:
            copies[id(node)].set("stroke-width", fmt(width*(1.85 if solid else 1.55)))
        root.insert(list(root).index(layers[0]), rim)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode") + "\n"


def inspect_svg(root):
    errors, warnings = set(), set()
    converted = root.get("data-icon-style") in STYLES[1:]
    strokes = ("currentColor", "black", "white") if converted else ("currentColor",)
    fills = ("none", *strokes) if converted else ("none",)
    if root.get("viewBox", "").split() != STYLE["viewBox"].split():
        errors.add("expected viewBox 0 0 24 24")

    def visit(node, inherited, sx=1, sy=1, tx=0, ty=0, known=True):
        style = inherited | node.attrib
        for key, value in re.findall(r"([\w-]+)\s*:\s*([^;]+)", node.get("style", "")):
            style[key] = value.strip()
        for op, data in re.findall(r"(\w+)\s*\(([^)]*)\)", node.get("transform", "")):
            v = numbers(data)
            require(v, "empty transform")
            if op == "translate":
                tx += sx*v[0]
                ty += sy*(v[1] if len(v) > 1 else 0)
            elif op == "scale":
                sx *= v[0]
                sy *= v[-1]
            else:
                known = False
                warnings.add(f"bounds unknown for {op} transform")
        if node.tag in KIND or node.tag == "ellipse" or node is root:
            width = float(style.get("stroke-width", "1").removesuffix("px"))
            if converted:
                for key in ("opacity", "fill-opacity", "stroke-opacity"):
                    if not 0 <= float(style.get(key, "1")) <= 1:
                        errors.add(f"invalid {key}")
                if width <= 0:
                    errors.add("nonpositive stroke width")
                if node.get("mask"):
                    if node.get("width") != "24" or node.get("height") != "24" or node.get("x") or node.get("y"):
                        errors.add("invalid knockout surface")
                    return
            if not converted and any(not math.isclose(abs(s)*width, 2, abs_tol=.001) for s in (sx, sy)):
                warnings.add("effective stroke-width differs from 2")
            if style.get("fill") not in fills:
                warnings.add("fill is not none")
            if style.get("stroke") not in strokes:
                warnings.add("stroke is not currentColor")
            for key in ("stroke-linecap", "stroke-linejoin"):
                if style.get(key) != "round":
                    warnings.add(f"expected round {key}")
            for x, y in points(node):
                if not known:
                    continue
                for c, s in ((tx+sx*x, sx), (ty+sy*y, sy)):
                    if not -.001 <= c <= 24.001:
                        errors.add("coordinates outside 0..24")
                    if min(c, 24-c) < 2 + abs(s)*width/2 - .001:
                        warnings.add("ink outside 2..22 safe area")
        for child in node:
            visit(child, style, sx, sy, tx, ty, known)

    visit(root, {})
    return errors, warnings


FAILURES = (OSError, ValueError, ET.ParseError, OverflowError, RecursionError, LookupError)


def check(args):
    print("Approximate bounds include stroke for safe area, sampled Beziers and arc extrema.")
    failed = False
    for path in args.files:
        try:
            svg = read(path)
            errors, warnings = inspect_svg(parse(svg))
            try:
                safe_tree(svg)
            except ValueError as exc:
                warnings.add(str(exc))
        except FAILURES as exc:
            errors, warnings = {str(exc)}, set()
        for level, issues in (("error", errors), ("warning", warnings)):
            for issue in sorted(issues):
                print(f"{path}: {level}: {issue}")
        if not errors:
            print(f"{path}: OK")
        failed |= bool(errors)
    return int(failed)


def safe_tree(svg):
    root = parse(svg)
    attrs = set(STYLE) | set("width height d points transform stroke-opacity opacity fill-opacity stroke-dasharray stroke-dashoffset".split())
    for fields in SHAPES.values():
        attrs.update(fields.split())
    masks = list(root.iter("mask"))
    if masks:
        require(root.get("data-icon-style") == "solid" and len(masks) == 1
                and root.find("mask") is masks[0] and masks[0].get("id")
                and len(masks[0]) and root.find("rect[@mask]") is not None, "invalid knockout mask")
    for node in root.iter():
        if node.tag is ET.Comment:
            continue
        require(node.tag in (KIND - {"icon", "arc"}) | {"ellipse", "svg", "g", "title", "desc", "mask"},
                f"unsupported SVG element {node.tag}")
        for key, value in node.items():
            if key == "data-icon-style" and node is root and value in STYLES[1:]:
                continue
            if key == "id" and node.tag == "mask" and re.fullmatch("forge-[0-9a-f]{16}", value):
                continue
            if key == "mask" and node.tag == "rect" and re.fullmatch(r"url\(#forge-[0-9a-f]{16}\)", value):
                require(root.find(f"mask[@id='{value[5:-1]}']") is not None, "missing knockout mask")
                continue
            require(key in attrs and re.fullmatch(r"[a-zA-Z0-9#.,%()+\s-]+", value)
                    and "url" not in value.lower(), f"unsupported SVG attribute {key}")
    return root


CSS = """
*{box-sizing:border-box}
body{margin:0;padding:32px 44px;background:#eff1f5;color:#19263d;font:16px Arial,sans-serif}
header,section,aside,div{display:flex;align-items:center}
header{height:70px;justify-content:space-between}
h1{margin:0;font-size:30px;letter-spacing:-1px}
small,aside{font:bold 12px monospace;letter-spacing:1px;color:#54647b}
aside{height:38px}
section{height:104px;margin-bottom:12px;background:white;border-radius:14px;overflow:hidden}
b,label{width:28%;padding-left:24px}
b{font-size:17px}
div{width:36%;height:100%;justify-content:space-evenly}
span{width:56px;display:grid;place-items:center}
section div:last-child{background:#152238;color:#f4f7ff}
svg{display:block}
"""


def render_chrome(page, height):
    chrome = os.getenv("ICON_FORGE_CHROME") or next((p for p in (shutil.which("chromium"),
                               shutil.which("google-chrome")) if p and os.access(p, os.X_OK)), None)
    if not chrome:
        raise ValueError("Chromium unavailable")
    with tempfile.TemporaryDirectory(dir=page.resolve().parent) as folder:
        target = Path(folder) / "sheet.png"
        cmd = [chrome, "--headless=new", "--disable-gpu", "--disable-background-networking",
               "--disable-sync", "--no-first-run", "--disable-extensions", "--disable-dev-shm-usage",
               "--host-resolver-rules=MAP * ~NOTFOUND", "--hide-scrollbars", "--no-pdf-header-footer",
               f"--user-data-dir={folder}/profile", f"--screenshot={target}",
               f"--window-size=1040,{height}", page.resolve().as_uri()]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")
        env = dict(os.environ, HOME=folder, TMPDIR=folder, XDG_CACHE_HOME=folder, XDG_CONFIG_HOME=folder)
        result = subprocess.run(cmd, env=env, capture_output=True, timeout=25)
        detail = result.stderr.decode(errors="replace").splitlines()
        require(result.returncode == 0 and target.is_file(), f"Chromium failed (exit {result.returncode}) " + (detail[0] if detail else ""))
        return target.read_bytes()


SIZES = (16, 24, 48)


def rename_mask(root, key):
    mask = root.find("mask")
    old = mask.get("id")
    mask.set("id", key)
    for node in root.iter("rect"):
        if node.get("mask") == f"url(#{old})":
            node.set("mask", f"url(#{key})")


def preview_copy(icon, suffix):
    result = copy.deepcopy(icon)
    mask = result.find("mask")
    if mask is not None:
        rename_mask(result, mask.get("id") + suffix)
    return result


def comparison(title, icons, height):
    sheet = ET.Element("svg", xmlns=NS, width="1040", height=str(height),
                       **{"font-family": "sans-serif", "font-weight": "bold"})

    def label(x, y, text, size=13):
        ET.SubElement(sheet, "text", x=str(x), y=str(y), fill="#243551",
                      **{"font-size": str(size)}).text = text

    ET.SubElement(sheet, "rect", width="1040", height=str(height), fill="#eff1f5")
    label(36, 48, title, 28)
    label(860, 46, "16   /   24   /   48 PX")
    for j, mode in enumerate(STYLES):
        label(244+198*j, 92, mode.upper())
    for i, (name, variants) in enumerate(icons):
        y = 110+152*i
        ET.SubElement(sheet, "rect", x="28", y=str(y), width="984", height="136", rx="12", fill="white")
        label(44, y+74, name, 15)
        for j, icon in enumerate(variants):
            x = 222+198*j
            ET.SubElement(sheet, "rect", x=str(x), y=str(y+68), width="198", height="68", fill="#152238")
            for k, size in enumerate(SIZES*2):
                preview = preview_copy(icon, f"-{i}-{j}-{k}")
                preview.attrib.update(x=str(x+(32,88,154)[k%3]-size//2),
                                      y=str(y+34+68*(k//3)-size//2),
                                      width=str(size), height=str(size),
                                      color="#19263d" if k < 3 else "#f4f7ff")
                sheet.append(preview)
    return ET.tostring(sheet, encoding="unicode")


def svg_sheet(title, icons, height):
    sheet = ET.Element("svg", xmlns=NS, width="1040", height=str(height),
                       **{"font-family": "sans-serif", "font-weight": "bold"})

    def rect(x, y, w, h, color, radius=0):
        ET.SubElement(sheet, "rect", x=str(x), y=str(y), width=str(w), height=str(h),
                      fill=color, rx=str(radius))

    def label(x, y, text, size=12, color="#54647b", anchor="start"):
        ET.SubElement(sheet, "text", x=str(x), y=str(y), fill=color,
                      **{"font-size": str(size), "text-anchor": anchor}).text = text

    rect(0, 0, 1040, height, "#eff1f5")
    label(44, 78, title, 30, "#19263d")
    label(996, 72, f"ICON FORGE   /   {len(icons):02d} ICONS", anchor="end")
    label(68, 125, "NAME")
    centers = (382, 482, 582, 725, 825, 925)
    for x, size in zip(centers, SIZES * 2):
        label(x, 125, f"{size} PX", anchor="middle")
    for i, (name, icon) in enumerate(icons):
        y = 140 + 116*i
        rect(44, y, 952, 104, "white", 14)
        rect(653, y, 343, 104, "#152238", 14)
        rect(653, y, 14, 104, "#152238")
        label(68, y+58, name, 17, "#19263d")
        for x, size in zip(centers, SIZES * 2):
            preview = preview_copy(icon, f"-{i}-{x}")
            sheet.append(preview)
            preview.attrib.update(x=str(x-size//2), y=str(y+52-size//2),
                                  width=str(size), height=str(size),
                                  color="#19263d" if x < 653 else "#f4f7ff")
    return ET.tostring(sheet, encoding="utf-8")


def rasterize(svg, height, folder):
    rsvg = ct.CDLL("librsvg-2.so.2")
    cairo = ct.CDLL("libcairo.so.2")
    ptr, integer = ct.c_void_p, ct.c_int

    def bind(lib, name, result, *args):
        func = getattr(lib, name)
        func.restype, func.argtypes = result, args
        return func

    load = bind(rsvg, "rsvg_handle_new_from_data", ptr, ct.c_char_p, ct.c_size_t, ptr)
    release = bind(rsvg, "g_object_unref", None, ptr)
    render = bind(rsvg, "rsvg_handle_render_cairo", integer, ptr, ptr)
    surface_new = bind(cairo, "cairo_image_surface_create", ptr, integer, integer, integer)
    surface_free = bind(cairo, "cairo_surface_destroy", None, ptr)
    create = bind(cairo, "cairo_create", ptr, ptr)
    destroy = bind(cairo, "cairo_destroy", None, ptr)
    save = bind(cairo, "cairo_surface_write_to_png", integer, ptr, ct.c_char_p)
    handle = load(svg, len(svg), None)
    require(handle, "librsvg could not parse sheet")
    surface = surface_new(0, 1040, height)  # CAIRO_FORMAT_ARGB32
    context = create(surface)
    try:
        require(render(handle, context), "librsvg rendering failed")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            target = Path(tmp) / "sheet.png"
            require(save(surface, os.fsencode(target)) == 0, "Cairo PNG encoding failed")
            return target.read_bytes()
    finally:
        destroy(context)
        surface_free(surface)
        release(handle)


def sheet(args):
    require(not args.png or args.png.resolve() != args.out.resolve(), "use separate HTML and PNG paths")
    for target in (args.out, args.png):
        if target:
            require(target.suffix.lower() != ".svg" and target.resolve() not in [p.resolve() for p in args.files],
                    "sheet output cannot overwrite an icon")
            require(args.force or not os.path.lexists(target), f"{target} exists, use --force to replace")
    title = html.escape(args.title)
    icons = []
    labels = "".join(f"<span>{size} PX</span>" for size in SIZES)
    rows = []
    for path in args.files:
        svg = read(path) if path.is_file() or path.suffix else show(str(path))
        if args.styles:
            try:
                variants = [safe_tree(styled(svg, mode, path)) for mode in STYLES]
            except FAILURES as exc:
                print(f"warning: skipping {path}: {exc}", file=sys.stderr)
                continue
            icons.append((path.stem, variants))
            continue
        root = safe_tree(styled(svg, args.style, path))
        icons.append((path.stem, root))
        previews = ""
        for k, size in enumerate(SIZES*2):
            preview = preview_copy(root, f"-{len(rows)}-{k}")
            preview.set("width", str(size))
            preview.set("height", str(size))
            if k == 3:
                previews += "</div><div>"
            previews += "<span>" + ET.tostring(preview, encoding="unicode") + "</span>"
        rows.append(f"<section><b>{html.escape(path.stem)}</b><div>{previews}</div></section>")
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title}</title><style>{CSS}</style><body>
<header><h1>{title}</h1><small>ICON FORGE &nbsp; / &nbsp; {len(rows):02d} ICONS</small></header>
<aside><label>NAME</label><div>{labels}</div><div>{labels}</div></aside>
{''.join(rows)}</body></html>
"""
    height = 180 + len(rows)*116
    if args.styles:
        require(icons, "no convertible icons for comparison")
        height = 130 + len(icons)*152
        grid = comparison(args.title, icons, height)
        page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title}</title><style>body{{margin:0;background:#eff1f5}}svg{{display:block}}</style>
<body>{grid}</body></html>
"""
    write(args.out, page, args.force)
    if args.png:
        try:
            data = render_chrome(args.out, height)
            renderer = "Chromium"
        except (*FAILURES, subprocess.SubprocessError) as chrome_error:
            try:
                drawing = grid.encode() if args.styles else svg_sheet(args.title, icons, height)
                data = rasterize(drawing, height, args.out.parent)
                renderer = "librsvg/Cairo"
            except (*FAILURES, AttributeError, ct.ArgumentError) as exc:
                print(f"warning: HTML only at {args.out}, PNG skipped: {chrome_error}, "
                      f"librsvg/Cairo: {exc}", file=sys.stderr)
                return
        args.png.parent.mkdir(parents=True, exist_ok=True)
        with args.png.open("wb" if args.force else "xb") as output:
            output.write(data)
        print(f"Wrote {args.png} with {renderer}")


def has_credit(root):
    return any(node.tag is ET.Comment and "Lucide" in (node.text or "") for node in root.iter())


def react(svg, name):
    root = safe_tree(svg)
    width = float(root.get("stroke-width", "2").removesuffix("px"))
    require(width > 0, "expected positive stroke width")
    hidden = '' if (root.findtext("title") or "").strip() else ' aria-hidden="true"'
    for key in ("width", "height", "stroke-width"):
        root.attrib.pop(key, None)
    root.set("stroke", "currentColor")
    for node in root.iter():
        if node.tag is ET.Comment:
            continue
        for key, value in list(node.items()):
            if "-" in key and not key.startswith("data-"):
                node.set(re.sub("-([a-z])", lambda m: m[1].upper(), key), node.attrib.pop(key))
        if not root.get("data-icon-style") and node.get("stroke") not in (None, "none"):
            node.set("stroke", "currentColor")
    markup = ET.tostring(root, encoding="unicode")
    markup = re.sub(r"<!--(.*?)-->", "", markup, flags=re.S)
    markup = markup.replace("{", "&#123;").replace("}", "&#125;")
    markup = markup.replace("<svg", '<svg width={size} height={size} strokeWidth={strokeWidth} className={className}' + hidden, 1)
    markup = re.sub(r'(<svg\b[^>]*?)(/?>)', r'\1 {...rest}\2', markup, count=1)
    markup = re.sub(r'strokeWidth="([0-9.eE+-]+)"',
                    lambda m: 'strokeWidth={strokeWidth * ' + fmt(float(m[1])/width) + '}', markup)
    hook = ""
    if root.find("mask") is not None:
        hook = "  const maskId = React.useId()\n"
        markup = re.sub(r'id="forge-[0-9a-f]{16}"', 'id={maskId}', markup)
        markup = re.sub(r'mask="url\(#forge-[0-9a-f]{16}\)"', 'mask={"url(#" + maskId + ")"}', markup)
    credit = f"// {CREDIT}\n" if has_credit(root) else ""
    return credit + f"""import * as React from "react"

type Props = Omit<React.SVGProps<SVGSVGElement>, "strokeWidth" | "size" | "ref"> & {{ size?: number | string, strokeWidth?: number }}

export default function {name}({{ size = 24, strokeWidth = {fmt(width)}, className, ...rest }}: Props): React.ReactElement {{
{hook}  return (
{chr(10).join('    '+line for line in markup.splitlines() if line.strip())}
  )
}}
"""


def export(args):
    src = args.source
    svg = read(Path(src)) if src.lower().endswith(".svg") else show(src)
    svg = styled(svg, args.style, src)
    root = safe_tree(svg)
    errors, _ = inspect_svg(root)
    require(not errors, ", ".join(sorted(errors)))
    credited = has_credit(root)
    name = args.alias or Path(src).stem
    require(re.fullmatch(r"[A-Za-z0-9_-]+", name), "invalid export name")
    if args.mask_suffix is not None:
        require(args.format == "svg" and args.mask_suffix, "--mask-suffix needs SVG output and a nonempty value")
        mask = root.find("mask")
        if mask is not None:
            # Keep the strict local-ID syntax used by safe_tree and React.
            seed = mask.get("id") + "-" + args.mask_suffix
            rename_mask(root, "forge-" + hashlib.sha256(seed.encode()).hexdigest()[:16])
    if args.alias:
        alias = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", name)
        alias = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", alias)
        alias = re.sub("[-_]+", "-", alias).lower().strip("-")
        require(alias, "invalid export alias")
        title = root.find("title")
        if title is None:
            title = ET.Element("title")
            root.insert(0, title)
        title.text = alias
    if args.alias or args.mask_suffix:
        root.set("xmlns", NS)
        ET.indent(root)
        svg = ET.tostring(root, encoding="unicode") + "\n"
    if args.format == "react":
        name = "".join(s[:1].upper()+s[1:] for s in re.split("[-_]", name))
        if name[:1].isdigit():
            name = "Icon" + name
        require(name and name != "React", "invalid React name")
        svg = react(svg, name)
        suffix = ".tsx"
    else:
        suffix = ".svg"
    output = args.to / (name + suffix)
    require(args.force or not os.path.lexists(output), f"{output} exists, use --force to replace")
    if credited:
        args.to.mkdir(parents=True, exist_ok=True)
        notice = args.to / "LUCIDE-LICENSE.txt"
        license_data = (LIB / "LICENSE").read_bytes()
        try:
            with notice.open("xb") as dest:
                dest.write(license_data)
        except FileExistsError:
            require(notice.is_file(), f"invalid license path: {notice}")
    write(output, svg, args.force)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)

    def command(name, description, handler):
        sub = commands.add_parser(name, help=description, description=description)
        sub.set_defaults(handler=handler)
        return sub

    def add_style(group):
        group.add_argument("--style", choices=STYLES, default="line", help="convert line artwork (default line)")

    sub = command("search", "Rank Lucide icons by names, tags and similar words.", search)
    sub.add_argument("words", nargs="+")
    sub.add_argument("--limit", type=int, default=10, help="maximum hits (default 10)")
    sub = command("show", "Print a library SVG to stdout.", lambda a: print(show(a.name), end=""))
    sub.add_argument("name")
    sub = command("compose", "Build a new SVG from a JSON specification.", compose)
    add_style(sub)
    sub.add_argument("spec", type=Path)
    sub.add_argument("--out", required=True, type=Path, help="new SVG path")
    sub.add_argument("--name", help="override the spec's kebab-case name")
    sub.add_argument("--force", action="store_true", help="replace an existing candidate")
    sub = command("check", "Estimate geometry bounds and check SVG styling.", check)
    sub.add_argument("files", nargs="+", type=Path)
    sub = command("sheet", "Compare SVGs at three sizes on light and dark backgrounds.", sheet)
    styles = sub.add_mutually_exclusive_group()
    add_style(styles)
    styles.add_argument("--styles", choices=["all"], help="compare all four styles side by side")
    sub.add_argument("files", nargs="+", type=Path, help="SVG paths or Lucide names")
    sub.add_argument("--out", required=True, type=Path, help="HTML output")
    sub.add_argument("--png", type=Path, help="optional PNG preview")
    sub.add_argument("--title", default="Icon candidates", help="sheet heading")
    sub.add_argument("--force", action="store_true", help="replace existing sheet outputs")
    sub = command("export", "Copy a library icon or local SVG into a project.", export)
    add_style(sub)
    sub.add_argument("source", help="Lucide name or .svg path")
    sub.add_argument("--to", required=True, type=Path, help="destination directory")
    sub.add_argument("--format", choices=["svg", "react"], default="svg")
    sub.add_argument("--mask-suffix", help="unique per inline SVG copy, hashed into the mask ID")
    sub.add_argument("--as", dest="alias", help="output name without extension")
    sub.add_argument("--force", action="store_true", help="replace an existing file")
    args = parser.parse_args()
    try:
        return args.handler(args)
    except FAILURES as exc:
        print("error:", " ".join(str(exc).splitlines()), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
