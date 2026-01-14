from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
import math

app = FastAPI(title="Egel Urjver (Lua-match) Web MVP")

# --- Color mapping approximating TikZ named colors used in Lua engine ---
TIKZ_TO_HEX = {
    "red": "#cc0000",
    "blue": "#005bbb",
    "green!60!black": "#0b5d1e",
    "orange!90!black": "#8a4b00",
    "purple": "#6a0dad",
    "teal!70!black": "#006a6a",
    "brown": "#7a3b00",
    "magenta": "#b000b0",
    "black": "#000000",
}

DEFAULT_COLORS = ["red","blue","green!60!black","orange!90!black","purple","teal!70!black","brown","magenta"]

def col_color(total_cols: int, col_index: int) -> str:
    # col_index: 1..total_cols (left->right)
    ones_index = total_cols - col_index + 1  # rightmost=1
    return DEFAULT_COLORS[(ones_index-1) % len(DEFAULT_COLORS)]

def ndigits(v: int) -> int:
    v = abs(int(v))
    if v == 0: return 1
    return int(math.floor(math.log10(v))) + 1

def digits_rev(v: int):
    v = int(v)
    if v == 0: return [0]
    out=[]
    while v>0:
        out.append(v%10)
        v//=10
    return out  # least->most

def parse_digits_units_first(x: int):
    x = abs(int(x))
    if x == 0: return [0]
    ds=[]
    while x>0:
        ds.append(x%10)
        x//=10
    return ds  # units first

def multiply_digits(A, B):
    # A,B: units-first
    m=len(A); n=len(B)
    P=[0]*(m+n+2)
    for i in range(m):
        carry=0
        for j in range(n):
            P[i+j]+=A[i]*B[j]
    carry=0
    for k in range(len(P)):
        total=P[k]+carry
        P[k]=total%10
        carry=total//10
    while len(P)>1 and P[-1]==0:
        P.pop()
    return P  # units-first

def svg_text(x, y, s, size=22, weight="bold", fill="#000", anchor="middle", family="Times New Roman, serif"):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-family="{family}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{s}</text>'

def svg_line(x1,y1,x2,y2, stroke="#000", width=2, opacity=1.0):
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{stroke}" stroke-width="{width}" opacity="{opacity}"/>'

def svg_grid(x0,y0,x1,y1, step, stroke="#35b7c8", width=1, opacity=0.22):
    # draw vertical and horizontal grid lines
    parts=[]
    # vertical
    x=x0
    while x<=x1+1e-9:
        parts.append(svg_line(x,y0,x,y1,stroke=stroke,width=width,opacity=opacity))
        x+=step
    # horizontal
    y=y0
    while y<=y1+1e-9:
        parts.append(svg_line(x0,y,x1,y,stroke=stroke,width=width,opacity=opacity))
        y+=step
    return "\n".join(parts)

def render_svg_lua_match(a: int, b: int,
                         unit: int = 56,
                         show_grid: bool = True,
                         add_mode: str = "egel",
                         show_marks: bool = True,
                         show_carry: bool = True,
                         carry_scale: float = 1.0,
                         mark_len_factor: float = 0.70,
                         mark_stack_step: float = 0.08):
    """
    Reproduces the Lua engine layout:
      A digits at (-2-i, i)
      dot-times-dot at (-1,0),(0,0),(1,0)
      B digits at (2+j, j) with Bms (most->least)
      blocks: x=j-i, y=2+i+j, tens at (x,y), ones at (x+1,y)
      Egel add (optional): underlines at triggering digits; carry row at yCarry=yMax+2
      result row at yRes=yCarry+1 (egel) else yMax+gap+1
    """
    A = parse_digits_units_first(a)
    B = parse_digits_units_first(b)
    m=len(A); n=len(B)
    # Bms: MS->LS
    Bms=[B[n-1-j] for j in range(n)]

    # blocks + ranges
    blocks=[]
    yMax=-10**9
    xMin=10**9
    xMax=-10**9
    for i in range(m):
        for j in range(n):
            ad=A[i]
            bd=Bms[j]
            p=ad*bd
            t=p//10
            u=p%10
            x_int=j-i
            y_int=2+i+j
            yMax=max(yMax,y_int)
            xMin=min(xMin,x_int)
            xMax=max(xMax,x_int+1)
            blocks.append({"i":i,"x":x_int,"y":y_int,"t":t,"u":u})

    # rows
    if add_mode=="egel":
        yCarry=yMax+2
        yRes=yCarry+1
    else:
        yCarry=None
        yRes=yMax+3  # simple default
    yLine=yRes

    # result chars from full product (no decimal in this MVP)
    P=multiply_digits(A,B)  # units-first
    chars=[str(d) for d in reversed(P)]
    while len(chars)>1 and chars[0]=="0":
        chars.pop(0)

    xRight=n
    startX=xRight-(len(chars)-1)

    # bbox expand
    xmin,xmax,ymin,ymax=10**9,-10**9,10**9,-10**9
    def upd(x,y):
        nonlocal xmin,xmax,ymin,ymax
        xmin=min(xmin,x); xmax=max(xmax,x)
        ymin=min(ymin,y); ymax=max(ymax,y)

    for i in range(m): upd(-2-i,i)
    upd(-1,0); upd(0,0); upd(1,0)
    for j in range(n): upd(2+j,j)
    for b0 in blocks:
        upd(b0["x"],b0["y"])
        upd(b0["x"]+1,b0["y"])
    for k in range(len(chars)): upd(startX+k,yRes)
    upd(startX,yLine); upd(xRight+1,yLine)

    # egel add computations (underline + carry row) identical to Lua
    underline={}  # underline[y][x]=count
    carry_at={}
    carry_src={}
    if add_mode=="egel":
        add_xMin, add_xMax = xMin, xMax
        add_cols = add_xMax - add_xMin + 1
        def x_to_colindex(x): return (x - add_xMin + 1)

        digits_by_col={x:[] for x in range(add_xMin, add_xMax+1)}
        for b0 in blocks:
            digits_by_col[b0["x"]].append({"x":b0["x"],"y":b0["y"],"d":b0["t"]})
            digits_by_col[b0["x"]+1].append({"x":b0["x"]+1,"y":b0["y"],"d":b0["u"]})

        carry_in=0
        for x in range(add_xMax, add_xMin-1, -1):
            u=carry_in
            tens_counter=0
            col_list=digits_by_col.get(x, [])
            col_list.sort(key=lambda it: it["y"])  # top->bottom (y grows down)
            for it in col_list:
                u += it["d"]
                if u >= 10:
                    produced = u//10
                    tens_counter += produced
                    u = u % 10
                    underline.setdefault(it["y"], {})
                    underline[it["y"]][it["x"]] = underline[it["y"]].get(it["x"], 0) + produced
            if tens_counter>0:
                carry_at[x-1]=tens_counter
                carry_src[x-1]=x
            carry_in=tens_counter

        # expand bbox for multi-digit carry to the left
        extra_left=xmin
        for tx,v in carry_at.items():
            k=ndigits(v)
            leftmost=tx-(k-1)
            extra_left=min(extra_left,leftmost)
        if extra_left < xmin:
            xmin = extra_left-1

        # allow a bit for multi-digit carry above
        upd(add_xMin-ndigits(999), yCarry)
        upd(add_xMax, yCarry)

    # pad bbox
    xmin -= 1; xmax += 1; ymin -= 1; ymax += 1

    # mapping to SVG coords
    def cx(x): return (x + 0.5) * unit
    def cy(y): return (y + 0.5) * unit  # SVG y grows down

    # overall canvas
    W = (xmax - xmin + 1) * unit
    H = (ymax - ymin + 1) * unit
    # translate so (xmin,ymin) maps to padding
    pad = int(unit*0.6)
    W2 = W + pad*2
    H2 = H + pad*2

    def X(x): return pad + (x - xmin) * unit
    def Y(y): return pad + (y - ymin) * unit
    def Cx(x): return pad + (x - xmin + 0.5) * unit
    def Cy(y): return pad + (y - ymin + 0.5) * unit

    parts=[]
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W2}" height="{H2}" viewBox="0 0 {W2} {H2}">')

    # grid (cyan) with opacity 0.22
    if show_grid:
        gx0 = X(xmin)
        gy0 = Y(ymin)
        gx1 = X(xmax+1)
        gy1 = Y(ymax+1)
        parts.append(svg_grid(gx0, gy0, gx1, gy1, step=unit, stroke="#35b7c8", width=1, opacity=0.22))

    # A digits
    for i in range(m):
        x=-2-i; y=i; d=A[i]
        parts.append(svg_text(Cx(x), Cy(y)+8, d, size=26, weight="bold", fill="#000"))

    # dot × dot
    parts.append(svg_text(Cx(-1), Cy(0)+8, "·", size=28, weight="bold"))
    parts.append(svg_text(Cx(0),  Cy(0)+8, "×", size=28, weight="bold"))
    parts.append(svg_text(Cx(1),  Cy(0)+8, "·", size=28, weight="bold"))

    # B digits (Bms)
    for j in range(n):
        x=2+j; y=j; d=Bms[j]
        parts.append(svg_text(Cx(x), Cy(y)+8, d, size=26, weight="bold"))

    # Block digits
    for b0 in blocks:
        x=b0["x"]; y=b0["y"]
        parts.append(svg_text(Cx(x),   Cy(y)+8, b0["t"], size=26, weight="bold"))
        parts.append(svg_text(Cx(x+1), Cy(y)+8, b0["u"], size=26, weight="bold"))

    # Egel underlines (ten-left-behind marks)
    if add_mode=="egel" and show_marks:
        add_xMin, add_xMax = xMin, xMax
        add_cols = add_xMax - add_xMin + 1
        def x_to_colindex(x): return (x - add_xMin + 1)

        for y,row in underline.items():
            for x,cnt in row.items():
                colidx = x_to_colindex(x)
                color_name = col_color(add_cols, colidx)
                stroke = TIKZ_TO_HEX.get(color_name, "#000")
                if cnt > 8:
                    # show count as small number just above
                    parts.append(svg_text(Cx(x), Cy(y)-6, cnt, size=14, weight="bold", fill=stroke))
                    continue
                # stack strokes on/near bottom grid line
                # bottom grid line y is (y+1) * unit from origin of grid; in translated coords:
                y_bottom = Y(y+1)  # exact grid line
                x1 = Cx(x) - (mark_len_factor*unit)/2
                x2 = Cx(x) + (mark_len_factor*unit)/2
                for k in range(cnt):
                    yy = y_bottom - (mark_stack_step*unit)*(k)  # stack upward
                    parts.append(svg_line(x1, yy, x2, yy, stroke=stroke, width=3, opacity=1.0))

    # Carry-count row
    if add_mode=="egel" and show_carry:
        add_xMin, add_xMax = xMin, xMax
        add_cols = add_xMax - add_xMin + 1
        def x_to_colindex(x): return (x - add_xMin + 1)

        for tx,v in carry_at.items():
            src = carry_src.get(tx, tx+1)
            src_colidx = x_to_colindex(src)
            color_name = col_color(add_cols, src_colidx)
            fill = TIKZ_TO_HEX.get(color_name, "#000")
            digs = digits_rev(v)  # least->most
            for i,d in enumerate(digs, start=0):
                x = tx - i
                parts.append(svg_text(Cx(x), Cy(yCarry)+8, d, size=int(22*carry_scale), weight="bold", fill=fill))

    # underline above answer row (yLine)
    y_line = Y(yLine)  # grid line at top of result row cell
    parts.append(svg_line(X(startX), y_line, X(xRight+1), y_line, stroke="#000", width=3, opacity=1.0))

    # result row chars
    for k,ch in enumerate(chars):
        x = startX + k
        parts.append(svg_text(Cx(x), Cy(yRes)+10, ch, size=28, weight="bold"))

    parts.append("</svg>")
    return "\n".join(parts)

@app.get("/", response_class=HTMLResponse)
def home():
    with open("static/index.html","r",encoding="utf-8") as f:
        return f.read()

@app.get("/render")
def render(
    a: int = Query(32),
    b: int = Query(56),
    unit: int = Query(56, ge=28, le=96),
    add_mode: str = Query("egel", pattern="^(egel|plain)$"),
    show_grid: bool = Query(True),
    show_marks: bool = Query(True),
    show_carry: bool = Query(True),
    carry_scale: float = Query(1.0, ge=0.6, le=2.5),
    mark_len_factor: float = Query(0.70, ge=0.3, le=1.0),
    mark_stack_step: float = Query(0.08, ge=0.02, le=0.2),
):
    svg = render_svg_lua_match(
        a=a, b=b, unit=unit,
        show_grid=show_grid,
        add_mode=add_mode,
        show_marks=show_marks,
        show_carry=show_carry,
        carry_scale=carry_scale,
        mark_len_factor=mark_len_factor,
        mark_stack_step=mark_stack_step,
    )
    return Response(content=svg, media_type="image/svg+xml")

app.mount("/static", StaticFiles(directory="static"), name="static")
