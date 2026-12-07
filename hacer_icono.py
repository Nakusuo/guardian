"""Genera guardian.ico (escudo con ojo) con Pillow."""
from PIL import Image, ImageDraw

def dibujar(n):
    s = n * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    m = s * 0.06
    pts = [(s*0.5, m), (s-m, s*0.2), (s-m, s*0.52), (s*0.5, s-m), (m, s*0.52), (m, s*0.2)]
    d.polygon(pts, fill="#1e1e24", outline="#4ec07a", width=max(2, s//24))
    cx, cy, rx, ry = s*0.5, s*0.46, s*0.27, s*0.15
    d.ellipse([cx-rx, cy-ry, cx+rx, cy+ry], fill="#e8e8ee")
    r = s*0.12
    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill="#4ec07a")
    r2 = s*0.05
    d.ellipse([cx-r2, cy-r2, cx+r2, cy+r2], fill="#10261a")
    return im.resize((n, n), Image.LANCZOS)

big = dibujar(256)
big.save("guardian.ico", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
print("guardian.ico listo")
