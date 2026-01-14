from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
import math

app = FastAPI(title="Egel Multiplication Visualizer (Lattice-style)")

# ---------- SVG helpers ----------
def svg_text(x, y, s, size=18, weight="normal", anchor="middle"):
    s = str(s)
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-family="Times New Roman, serif" font-weight="{weight}" text-anchor="{anchor}">{s}</text>'

def svg_line(x1,y1,x2,y2, stroke="black", width=1):
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{stroke}" stroke-width="{width}"/>'

def svg_rect(x,y,w,h, stroke="black", width=1, fill="none"):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" stroke="{stroke}" stroke-width="{width}" fill="{fill}"/>'

def svg_tick(x_center, y_base, tick_len=14, stroke="black", width=2):
    # small horizontal underline centered at x_center, placed at y_base
    x1 = x_center - tick_len/2
    x2 = x_center + tick_len/2
    return svg_line(x1, y_base, x2, y_base, stroke=stroke, width=width)

# ---------- core algorithm ----------
def lattice_data(a: int, b: int):
    # digits left->right
    A = list(map(int, str(abs(a))))
    B = list(map(int, str(abs(b))))
    n = len(A)
    m = len(B)
    tens = [[0]*n for _ in range(m)]
    ones = [[0]*n for _ in range(m)]
    for r in range(m):         # B row top->bottom
        for c in range(n):     # A col left->right
            p = B[r]*A[c]
            tens[r][c] = p // 10
            ones[r][c] = p % 10

    # diagonal bins: index k from 0..n+m
    # tens contribute to diag (r+c), ones to diag (r+c+1)
    bins = [[] for _ in range(n+m+1)]  # list of (digit, kind, r, c)
    for r in range(m):
        for c in range(n):
            bins[r+c].append((tens[r][c], "t", r, c))
            bins[r+c+1].append((ones[r][c], "o", r, c))

    return A, B, tens, ones, bins

def compute_diagonals_with_marks(bins, carry_font=True):
    # Process from last diag to first, like lattice multiplication.
    # Return result digits (string), carries per diag, and tick positions per diag item.
    K = len(bins) - 1
    carry = 0
    result_digits = []
    carry_out_list = [0]*(K+1)  # carry after each diag processed (for display)
    tick_flags = [[0]*len(bins[k]) for k in range(K+1)]  # 1 means tick under this item

    for k in range(K, -1, -1):
        items = bins[k]

        # total sum for arithmetic correctness
        total = carry + sum(d for d,_,_,_ in items)
        digit = total % 10
        carry_next = total // 10

        # For Egel tick placement: simulate top->bottom addition of rendered digits,
        # counting the moment the running total crosses a multiple of 10.
        # We do it using floor(total/10) jumps with carry included.
        # Ordering: approximate top->bottom by (row, kind) where tens are higher in the cell.
        #   tens ("t") placed higher than ones ("o") in same row/cell.
        # We'll sort by (r, 0 for 't', 1 for 'o') to match visual top->bottom.
        sorted_idx = sorted(range(len(items)), key=lambda i: (items[i][2], 0 if items[i][1]=="t" else 1))
        running = carry
        prev_tens = running // 10
        for i in sorted_idx:
            d,_,_,_ = items[i]
            if d == 0:
                running += 0
                continue
            running += d
            new_tens = running // 10
            if new_tens > prev_tens:
                tick_flags[k][i] = new_tens - prev_tens  # usually 1
            prev_tens = new_tens

        result_digits.append(digit)
        carry_out_list[k] = carry_next
        carry = carry_next

    # result_digits currently from least significant? We appended from K..0 so it's MSB-first in reverse.
    # Let's rebuild properly: we processed K->0, each 'digit' is next most significant moving left.
    result_digits = list(reversed(result_digits))
    # strip leading zeros
    s = "".join(map(str, result_digits)).lstrip("0") or "0"
    return s, carry_out_list, tick_flags

# ---------- rendering ----------
def render_svg(a: int, b: int,
               mode: str = "egel",
               cell: int = 56,
               pad: int = 18,
               header: int = 48,
               show_grid: bool = True,
               show_ticks: bool = True,
               show_carry: bool = True,
               tick_y_offset: float = 0.0,
               carry_scale: float = 1.0,
               tick_len: float = 14.0,
               tick_width: float = 2.0):
    A, B, tens, ones, bins = lattice_data(a,b)
    n, m = len(A), len(B)

    result_str, carry_out_list, tick_flags = compute_diagonals_with_marks(bins)

    # Canvas geometry
    grid_w = n * cell
    grid_h = m * cell
    w = pad*2 + grid_w + 90
    h = pad*2 + header + grid_h + 90

    x0 = pad
    y0 = pad + header

    parts = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">')

    # Background (transparent)
    # parts.append(svg_rect(0,0,w,h, stroke="none", fill="white"))

    # Draw grid
    if show_grid:
        for r in range(m):
            for c in range(n):
                x = x0 + c*cell
                y = y0 + r*cell
                parts.append(svg_rect(x,y,cell,cell, stroke="black", width=1))
                # diagonal
                parts.append(svg_line(x+cell, y, x, y+cell, stroke="black", width=1))

    # Top digits A
    for c, d in enumerate(A):
        x = x0 + c*cell + cell/2
        y = y0 - cell*0.35
        parts.append(svg_text(x,y,d,size=int(22),weight="bold"))

    # Left digits B
    for r, d in enumerate(B):
        x = x0 - cell*0.35
        y = y0 + r*cell + cell/2 + 6
        parts.append(svg_text(x,y,d,size=int(22),weight="bold"))

    # Products in cells
    for r in range(m):
        for c in range(n):
            x = x0 + c*cell
            y = y0 + r*cell
            # tens in upper triangle (top-right-ish)
            parts.append(svg_text(x+cell*0.72, y+cell*0.32, tens[r][c], size=18))
            # ones in lower triangle (bottom-left-ish)
            parts.append(svg_text(x+cell*0.28, y+cell*0.82, ones[r][c], size=18))

    # Diagonal sums + result line
    # Place result digits along bottom, aligned with diagonals: there are n+m digits
    res_digits = list(map(int, result_str))
    # To align, we compute all digits from full lattice (n+m) including leading zeros:
    # We'll build full list from diagonal arithmetic again.
    # Recompute full digits:
    _, _, _bins = A, B, bins
    # Make full digits list:
    K = len(bins) - 1
    carry = 0
    full_digits = []
    for k in range(K, -1, -1):
        total = carry + sum(d for d,_,_,_ in bins[k])
        full_digits.append(total % 10)
        carry = total // 10
    full_digits = list(reversed(full_digits))
    # Ensure exactly n+m digits (K+1 == n+m+1). We may have an extra leading digit; keep all and draw.
    # We'll draw all K+1 digits (includes far-left carry output digit).
    out_digits = full_digits

    # Baseline for result
    y_res = y0 + grid_h + 48
    parts.append(svg_line(x0-10, y_res-20, x0+grid_w+10, y_res-20, stroke="black", width=2))

    # Digit x positions: one per diagonal boundary, from rightmost (LSB) at x0+grid_w to left
    # We'll place K+1 digits spaced cell/2, approximating gelosia diagonal endpoints.
    # Use a consistent map: index i in [0..K] left->right:
    # x = x0 + (i - 1) * (cell/2) ??? Better: place under diagonal intersection points.
    # Simpler: evenly distribute across (grid_w + cell) with step cell/2
    step = cell/2
    start_x = x0 + grid_w + cell*0.1
    xs = [start_x - i*step for i in range(K+1)]  # right to left
    xs = list(reversed(xs))  # left->right

    # Draw carry row (optional)
    if show_carry and mode == "egel":
        # carry_out_list[k] is carry after processing diag k (from algorithm function),
        # but our display wants carries above the result digits (excluding the far-leftmost maybe).
        # We'll display carry for each position i (left->right), aligned with out_digits[i].
        for i in range(K+1):
            cval = carry_out_list[i]
            if cval == 0:
                continue
            parts.append(svg_text(xs[i], y_res-34, cval, size=int(18*carry_scale), weight="bold"))

    # Draw result digits
    for i, d in enumerate(out_digits):
        parts.append(svg_text(xs[i], y_res, d, size=26, weight="bold"))

    # Draw ticks under addends that triggered tens (optional)
    if show_ticks and mode == "egel":
        # For each bin k, for each item flagged, draw tick under that digit in its cell.
        for k, items in enumerate(bins):
            for idx, (d, kind, r, c) in enumerate(items):
                tcount = tick_flags[k][idx]
                if tcount <= 0:
                    continue
                # digit position
                x = x0 + c*cell
                y = y0 + r*cell
                if kind == "t":
                    dx = x + cell*0.72
                    dy = y + cell*0.32
                else:
                    dx = x + cell*0.28
                    dy = y + cell*0.82
                # place underline slightly below digit; adjust with tick_y_offset
                base = dy + 10 + tick_y_offset
                for j in range(tcount):
                    parts.append(svg_tick(dx, base + j*6, tick_len=tick_len, stroke="black", width=tick_width))

    parts.append("</svg>")
    return "\n".join(parts)

# ---------- routes ----------
@app.get("/", response_class=HTMLResponse)
def home():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/render")
def render(
    a: int = Query(32),
    b: int = Query(56),
    mode: str = Query("egel", pattern="^(clean|egel)$"),
    cell: int = Query(56, ge=28, le=96),
    show_grid: bool = Query(True),
    show_ticks: bool = Query(True),
    show_carry: bool = Query(True),
    tick_y_offset: float = Query(0.0, ge=-20.0, le=20.0),
    carry_scale: float = Query(1.2, ge=0.6, le=2.5),
    tick_len: float = Query(14.0, ge=6.0, le=30.0),
    tick_width: float = Query(2.0, ge=1.0, le=5.0),
):
    svg = render_svg(
        a=a, b=b, mode=mode, cell=cell,
        show_grid=show_grid,
        show_ticks=show_ticks,
        show_carry=show_carry,
        tick_y_offset=tick_y_offset,
        carry_scale=carry_scale,
        tick_len=tick_len,
        tick_width=tick_width,
    )
    return Response(content=svg, media_type="image/svg+xml")

app.mount("/static", StaticFiles(directory="static"), name="static")
