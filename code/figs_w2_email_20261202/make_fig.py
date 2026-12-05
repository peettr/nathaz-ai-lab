"""Mesh figure for the Jiawei update: W2-40 sections (rendered from the actual blockMesh, colab_mesh_logs/)
plus y-z wake sections at x = 3D for 40/20/10 layers, drawn from the generator spacing (wake block: NC uniform cells over |y|<a, a = R/sqrt2)."""
import math, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.image as mpimg
src = "../ogrid_w2_20261202/colab_mesh_logs/"
fig = plt.figure(figsize=(15, 10.5))
for i, (f, t) in enumerate([("W2-40_full.png", "(a) Full domain, z = 0"), ("W2-40_cylinder.png", "(b) Near the cylinder"), ("W2-40_corner.png", "(c) Leading corner")]):
    ax = fig.add_axes([0.01 + i*0.33, 0.47, 0.32, 0.48]); ax.imshow(mpimg.imread(src + f)); ax.axis("off"); ax.set_title(t, fontsize=12)
R, NC = 2.0, 120; a = R/math.sqrt(2); dy = 2*a/NC
for j, nz in enumerate([40, 20, 10]):
    ax = fig.add_axes([0.06 + j*0.32, 0.06, 0.26, 0.34])
    dz = 4.0/nz; ylo, yhi = -0.75, 0.75
    k0 = math.ceil((ylo + a)/dy); y = -a + k0*dy
    while y <= yhi: ax.plot([y, y], [0, 4], lw=0.5, color="#1f4e79"); y += dy
    for k in range(nz + 1): ax.plot([ylo, yhi], [k*dz]*2, lw=0.6, color="#1f4e79")
    ax.set_xlim(ylo, yhi); ax.set_ylim(0, 4); ax.set_xlabel("y/D"); ax.set_ylabel("z/D")
    ax.set_title("(%s) Wake section x = 3D: %d spanwise layers\n" % ("def"[j], nz) + r"$\Delta y$ = %.4fD, $\Delta z$ = %.2fD" % (dy, dz), fontsize=11)
fig.suptitle("Square cylinder O-grid W2 (NC = 120, first cell 0.003D, wake dx = 0.02D to x = 4.5D); 40 layers = 4.42M cells, 20 = 2.21M, 10 = 1.10M", fontsize=12)
fig.savefig("W2_mesh_overview.png", dpi=150)
