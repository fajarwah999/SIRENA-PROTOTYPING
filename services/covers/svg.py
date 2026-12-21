"""Sampul buku buatan sendiri (SVG) per kategori. Tanpa internet dan tanpa pustaka tambahan.

Setiap buku mendapat sampul unik: warna dasar mengikuti kategori, motif ilustrasi mengikuti kategori,
dan posisi hiasan digeser deterministik dari ID buku. Judul dan penulis ditulis di sampul.
"""
import hashlib
from xml.sax.saxutils import escape

W, H = 300, 450
# (warna gelap, warna terang) per kategori, urutan sama dengan GRAD di web
PALETTE = {
    "Jaringan Komputer": ("#0a4fa8", "#1e90e6"), "Kecerdasan Buatan & Data": ("#5b21b6", "#c026d3"),
    "Basis Data & Sistem": ("#0f6b62", "#14a37f"), "Pemrograman & RPL": ("#1d3a8a", "#3b6fe0"),
    "Keamanan Siber": ("#9f1239", "#e11d48"), "Penelitian & Statistik": ("#334155", "#64748b"),
    "Desain & Interaksi": ("#0e7490", "#0891b2"), "Matematika": ("#3f6212", "#65a30d"),
    "Manajemen & Bisnis": ("#9a3412", "#ea580c"), "Sastra Klasik": ("#7c2d12", "#b45309"),
    "Fantasi & Fiksi Ilmiah": ("#831843", "#db2777"), "Misteri & Thriller": ("#164e63", "#0e7490"),
    "Fiksi Populer & Remaja": ("#365314", "#4d7c0f"), "Sejarah & Biografi": ("#4c1d95", "#7c3aed"),
    "Sains Populer": ("#7f1d1d", "#dc2626"), "Psikologi & Pengembangan Diri": ("#1e3a5f", "#2563eb"),
    "Filsafat & Sosial": ("#134e4a", "#0d9488"),
}
DEFAULT = ("#0a4fa8", "#1e90e6")
W1 = 'fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
W5 = W1.replace('stroke-width="3"', 'stroke-width="5"')


def _h(book_id):
    return int(hashlib.md5(book_id.encode()).hexdigest(), 16)


def _motif(cat, cx, cy, s, j):
    """Ilustrasi sederhana di pusat (cx, cy). s = skala, j = angka acak 0..99 untuk variasi."""
    o = 'opacity=".95"'
    if cat == "Jaringan Komputer":
        pts = [(-1, -.6), (0, -1), (1, -.5), (-.7, .7), (.8, .8), (0, 0)]
        ln = "".join(f'<line x1="{cx+a*s}" y1="{cy+b*s}" x2="{cx+c*s}" y2="{cy+d*s}" {W1}/>' for (a, b), (c, d) in
                     [(pts[5], p) for p in pts[:5]] + [(pts[0], pts[1]), (pts[1], pts[2]), (pts[3], pts[4])])
        return ln + "".join(f'<circle cx="{cx+a*s}" cy="{cy+b*s}" r="{9 if i == 5 else 7}" fill="#ffc400"/>' for i, (a, b) in enumerate(pts))
    if cat == "Kecerdasan Buatan & Data":
        return (f'<rect x="{cx-.7*s}" y="{cy-.7*s}" width="{1.4*s}" height="{1.4*s}" rx="14" {W1}/>'
                f'<rect x="{cx-.3*s}" y="{cy-.3*s}" width="{.6*s}" height="{.6*s}" rx="6" fill="#ffc400"/>'
                + "".join(f'<line x1="{cx+k*.35*s}" y1="{cy-.7*s}" x2="{cx+k*.35*s}" y2="{cy-.95*s}" {W1}/><line x1="{cx+k*.35*s}" y1="{cy+.7*s}" x2="{cx+k*.35*s}" y2="{cy+.95*s}" {W1}/>'
                          f'<line x1="{cx-.7*s}" y1="{cy+k*.35*s}" x2="{cx-.95*s}" y2="{cy+k*.35*s}" {W1}/><line x1="{cx+.7*s}" y1="{cy+k*.35*s}" x2="{cx+.95*s}" y2="{cy+k*.35*s}" {W1}/>' for k in (-1, 0, 1)))
    if cat == "Basis Data & Sistem":
        out = ""
        for i, dy in enumerate((-.7, 0, .7)):
            y = cy + dy * s
            out += f'<path d="M{cx-.8*s} {y} v{.5*s} a{.8*s} {.28*s} 0 0 0 {1.6*s} 0 v{-.5*s}" {W1}/><ellipse cx="{cx}" cy="{y}" rx="{.8*s}" ry="{.28*s}" fill="{"#ffc400" if i == 0 else "rgba(255,255,255,.18)"}" stroke="#fff" stroke-width="3"/>'
        return out
    if cat == "Pemrograman & RPL":
        return (f'<polyline points="{cx-.35*s},{cy-.7*s} {cx-1*s},{cy} {cx-.35*s},{cy+.7*s}" {W1}/>'
                f'<polyline points="{cx+.35*s},{cy-.7*s} {cx+1*s},{cy} {cx+.35*s},{cy+.7*s}" {W1}/>'
                f'<line x1="{cx+.15*s}" y1="{cy-.8*s}" x2="{cx-.15*s}" y2="{cy+.8*s}" stroke="#ffc400" stroke-width="6" stroke-linecap="round"/>')
    if cat == "Keamanan Siber":
        return (f'<path d="M{cx} {cy-s} L{cx+.85*s} {cy-.6*s} V{cy+.1*s} Q{cx+.85*s} {cy+.7*s} {cx} {cy+s} Q{cx-.85*s} {cy+.7*s} {cx-.85*s} {cy+.1*s} V{cy-.6*s} Z" {W1}/>'
                f'<rect x="{cx-.3*s}" y="{cy-.05*s}" width="{.6*s}" height="{.45*s}" rx="5" fill="#ffc400"/><path d="M{cx-.18*s} {cy-.05*s} v{-.2*s} a{.18*s} {.18*s} 0 0 1 {.36*s} 0 v{.2*s}" {W1}/>')
    if cat == "Penelitian & Statistik":
        bars = "".join(f'<rect x="{cx-.9*s+i*.4*s}" y="{cy+.8*s-h*s}" width="{.28*s}" height="{h*s}" rx="4" fill="{"#ffc400" if i == 3 else "rgba(255,255,255,.85)"}"/>' for i, h in enumerate((.5, .9, .7, 1.4, 1.1)))
        return bars + f'<line x1="{cx-1*s}" y1="{cy+.85*s}" x2="{cx+1*s}" y2="{cy+.85*s}" {W1}/>'
    if cat == "Desain & Interaksi":
        return (f'<path d="M{cx-.8*s} {cy+.8*s} L{cx-.55*s} {cy+.25*s} L{cx+.6*s} {cy-.9*s} L{cx+.95*s} {cy-.55*s} L{cx-.2*s} {cy+.6*s} Z" {W1}/>'
                f'<line x1="{cx+.35*s}" y1="{cy-.65*s}" x2="{cx+.7*s}" y2="{cy-.3*s}" stroke="#ffc400" stroke-width="6" stroke-linecap="round"/>'
                f'<circle cx="{cx-.7*s}" cy="{cy+.85*s}" r="7" fill="#ffc400"/>')
    if cat == "Matematika":
        return (f'<path d="M{cx+.8*s} {cy-.9*s} H{cx-.8*s} L{cx+.1*s} {cy} L{cx-.8*s} {cy+.9*s} H{cx+.8*s}" {W5}/>'
                f'<circle cx="{cx+.9*s}" cy="{cy+.9*s}" r="8" fill="#ffc400"/>')
    if cat == "Manajemen & Bisnis":
        return (f'<polyline points="{cx-1*s},{cy+.7*s} {cx-.35*s},{cy+.1*s} {cx+.1*s},{cy+.45*s} {cx+.95*s},{cy-.7*s}" {W5}/>'
                f'<polyline points="{cx+.5*s},{cy-.75*s} {cx+.95*s},{cy-.7*s} {cx+.9*s},{cy-.25*s}" {W5}/>'
                f'<circle cx="{cx-.35*s}" cy="{cy+.1*s}" r="9" fill="#ffc400"/>')
    if cat == "Sastra Klasik":
        return (f'<path d="M{cx} {cy-.6*s} Q{cx-.6*s} {cy-.9*s} {cx-1*s} {cy-.7*s} V{cy+.7*s} Q{cx-.6*s} {cy+.5*s} {cx} {cy+.8*s} Q{cx+.6*s} {cy+.5*s} {cx+1*s} {cy+.7*s} V{cy-.7*s} Q{cx+.6*s} {cy-.9*s} {cx} {cy-.6*s} Z" {W1}/>'
                f'<line x1="{cx}" y1="{cy-.6*s}" x2="{cx}" y2="{cy+.8*s}" {W1}/>'
                f'<path d="M{cx+.15*s} {cy-.2*s} q{.3*s} {-.15*s} {.6*s} 0" {W1}/><path d="M{cx+.15*s} {cy+.15*s} q{.3*s} {-.15*s} {.6*s} 0" {W1}/>')
    if cat == "Fantasi & Fiksi Ilmiah":
        star = lambda x, y, r: f'<path d="M{x} {y-r} L{x+r*.28} {y-r*.28} L{x+r} {y} L{x+r*.28} {y+r*.28} L{x} {y+r} L{x-r*.28} {y+r*.28} L{x-r} {y} L{x-r*.28} {y-r*.28} Z" fill="#ffc400"/>'
        return (f'<circle cx="{cx}" cy="{cy}" r="{.55*s}" {W1}/><ellipse cx="{cx}" cy="{cy}" rx="{1*s}" ry="{.25*s}" transform="rotate(-20 {cx} {cy})" {W1}/>'
                + star(cx + .85 * s, cy - .8 * s, 16) + star(cx - .9 * s, cy + .75 * s, 11))
    if cat == "Misteri & Thriller":
        return (f'<circle cx="{cx-.15*s}" cy="{cy-.15*s}" r="{.6*s}" {W5}/><line x1="{cx+.3*s}" y1="{cy+.3*s}" x2="{cx+.95*s}" y2="{cy+.95*s}" stroke="#ffc400" stroke-width="9" stroke-linecap="round"/>'
                f'<text x="{cx-.15*s}" y="{cy+.02*s}" text-anchor="middle" font-size="{.7*s}" font-weight="800" fill="#fff" font-family="sans-serif">?</text>')
    if cat == "Fiksi Populer & Remaja":
        return (f'<path d="M{cx} {cy+.9*s} C{cx-1.4*s} {cy-.1*s} {cx-.8*s} {cy-1*s} {cx} {cy-.35*s} C{cx+.8*s} {cy-1*s} {cx+1.4*s} {cy-.1*s} {cx} {cy+.9*s} Z" fill="rgba(255,255,255,.18)" stroke="#fff" stroke-width="3" stroke-linejoin="round"/>'
                f'<circle cx="{cx+.9*s}" cy="{cy-.85*s}" r="8" fill="#ffc400"/>')
    if cat == "Sejarah & Biografi":
        cols = "".join(f'<rect x="{cx-.75*s+i*.42*s}" y="{cy-.3*s}" width="{.2*s}" height="{.9*s}" fill="rgba(255,255,255,.9)"/>' for i in range(4))
        return (f'<path d="M{cx-1*s} {cy-.3*s} L{cx} {cy-.95*s} L{cx+1*s} {cy-.3*s} Z" fill="#ffc400"/>' + cols +
                f'<rect x="{cx-1*s}" y="{cy+.7*s}" width="{2*s}" height="{.14*s}" rx="3" fill="#fff"/>')
    if cat == "Sains Populer":
        return (f'<path d="M{cx-.3*s} {cy-.95*s} H{cx+.3*s} M{cx-.2*s} {cy-.95*s} V{cy-.2*s} L{cx-.85*s} {cy+.8*s} H{cx+.85*s} L{cx+.2*s} {cy-.2*s} V{cy-.95*s}" {W1}/>'
                f'<path d="M{cx-.6*s} {cy+.45*s} H{cx+.6*s} L{cx+.85*s} {cy+.8*s} H{cx-.85*s} Z" fill="#ffc400"/><circle cx="{cx+.1*s}" cy="{cy+.1*s}" r="6" fill="#fff"/><circle cx="{cx-.15*s}" cy="{cy+.25*s}" r="4" fill="#fff"/>')
    if cat == "Psikologi & Pengembangan Diri":
        return (f'<circle cx="{cx}" cy="{cy-.3*s}" r="{.5*s}" {W1}/><path d="M{cx-1*s} {cy+.95*s} Q{cx-1*s} {cy+.3*s} {cx} {cy+.3*s} Q{cx+1*s} {cy+.3*s} {cx+1*s} {cy+.95*s}" {W1}/>'
                f'<circle cx="{cx+.85*s}" cy="{cy-.85*s}" r="9" fill="#ffc400"/>')
    if cat == "Filsafat & Sosial":
        return (f'<line x1="{cx}" y1="{cy-.9*s}" x2="{cx}" y2="{cy+.9*s}" {W1}/><line x1="{cx-1*s}" y1="{cy-.55*s}" x2="{cx+1*s}" y2="{cy-.55*s}" {W1}/>'
                f'<path d="M{cx-1*s} {cy-.55*s} l{-.3*s} {.7*s} h{.6*s} Z M{cx+1*s} {cy-.55*s} l{-.3*s} {.7*s} h{.6*s} Z" fill="rgba(255,255,255,.25)" stroke="#fff" stroke-width="3" stroke-linejoin="round"/>'
                f'<rect x="{cx-.45*s}" y="{cy+.85*s}" width="{.9*s}" height="{.12*s}" rx="3" fill="#ffc400"/>')
    return f'<rect x="{cx-.7*s}" y="{cy-.9*s}" width="{1.4*s}" height="{1.8*s}" rx="8" {W1}/>'


def _wrap(text, width, max_lines):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(1, width - 1)].rstrip() + "…"
    return lines


def cover_svg(book):
    cat = book.get("category", "")
    c1, c2 = PALETTE.get(cat, DEFAULT)
    j = _h(book.get("biblio_id", "x"))
    gid = "g%d" % (j % 100000)
    title = " ".join(str(book.get("title", "")).split())
    author = str(book.get("author", "")).split(",")[0].strip()
    lines = _wrap(title, 13, 4)
    size = 32 if max((len(l) for l in lines), default=0) <= 9 else 27 if max((len(l) for l in lines), default=0) <= 11 else 24
    tspans = "".join(f'<tspan x="150" dy="{0 if i == 0 else size*1.22:.1f}">{escape(l)}</tspan>' for i, l in enumerate(lines))
    # hiasan latar: lingkaran besar yang bergeser per buku
    bx, by = 160 + (j % 130), 330 + ((j >> 8) % 90)
    cx2, cy2 = 20 + ((j >> 4) % 90), 120 + ((j >> 12) % 80)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Sampul: {escape(title, {'"': '&quot;'})}">
<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>
<rect width="{W}" height="{H}" fill="url(#{gid})"/>
<circle cx="{bx}" cy="{by}" r="130" fill="#fff" opacity=".09"/><circle cx="{cx2}" cy="{cy2}" r="70" fill="#fff" opacity=".07"/>
<rect x="0" y="0" width="14" height="{H}" fill="#000" opacity=".22"/><rect x="14" y="0" width="3" height="{H}" fill="#fff" opacity=".18"/>
<g transform="translate(8 0)">{_motif(cat, 150, 118, 52, j % 100)}</g>
<line x1="60" y1="205" x2="250" y2="205" stroke="#ffc400" stroke-width="3" stroke-linecap="round"/>
<text x="150" y="240" text-anchor="middle" font-family="Georgia,'Times New Roman',serif" font-weight="700" font-size="{size}" fill="#fff">{tspans}</text>
<text x="150" y="405" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="17" font-weight="700" fill="#fff" opacity=".95">{escape(author[:30])}</text>
<text x="150" y="428" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10" letter-spacing="1.5" fill="#fff" opacity=".75">{escape(cat.upper()[:34])}</text>
</svg>'''
