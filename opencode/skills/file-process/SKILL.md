---
name: file-process
description: File conversion and processing. Trigger when user needs background removal, image compression, Markdown beautification, PDF-to-image conversion, or video I/O.
---

# File Process

### Background Removal by Color Distance

Treat pixel $p$ and background $b$ as BGR triples. For either, a scalar $v$ denotes $(v,v,v)$. Ignore existing alpha. The default threshold is 10; cropping is off by default.

$$
d(p,b)=\sum_{j\in\{B,G,R\}}|p_j-b_j|,
\qquad
\alpha(p)=
\begin{cases}
255 & d(p,b)\ge \text{thresh},\\
0 & d(p,b)<\text{thresh}.
\end{cases}
$$

Preserve pixel colors and replace alpha with $\alpha(p)$. If cropping is enabled, crop to the bounding box of opaque pixels. Keep the original dimensions if all pixels are transparent.

### Image Resizing to a File Size Limit

Resize the original image at fixed encoding quality (OpenCV defaults to 95 for JPEG). Defaults: size limit $L=2^{20}$ bytes, tolerance $\varepsilon=10^{-3}$, and at most $N=100$ iterations.

Let $B(I)$ be the encoded size in bytes. Only resize images with $B(I)>L$. Set $t_0=1-\varepsilon/2$, $r_0=Lt_0/B(I)$, and $c_0=1$. At iteration $k$, compute:

$$
\begin{aligned}
s_k&=\min(2,r_{k-1}t_{k-1}/c_{k-1}),\\
I_k&=\operatorname{scale}(I,s_k),\\
r_k&=\operatorname{height}(I_k)/\operatorname{height}(I),\\
c_k&=B(I_k)/L.
\end{aligned}
$$

`scale` preserves the aspect ratio and uses linear interpolation. Round each dimension to an integer of at least 1 pixel.

Stop when $1-\varepsilon<c_k<1$ or $k=N$. If $c_k$ matches either of the last two available ratios, set $t_k=1-\varepsilon U$ with $U$ drawn uniformly from $[0,1)$. Otherwise, keep $t_k=t_{k-1}$.

Return the largest encoded candidate strictly below $L$, even if outside tolerance. Fail if none qualifies.

### Markdown Beautification

1. **Code Formatting** - Wrap code examples in code blocks
2. **Manual Processing** - Markdown structure is unpredictable; handle case-by-case manually
3. **Quality Verification** - Check content integrity after processing
4. **Structure Enhancement** - Add header numbering, convert lists to headers, etc.
5. **Zero Content Changes** - Never modify any text content

### PDF to Images

Use `pdftoppm` (Poppler) to convert PDF pages to images; do not write a custom conversion script. Check its help before choosing options:

```bash
pdftoppm -h
```

### Video I/O

For video processing, use the `supervision` library:

```python
import supervision as sv

help(sv.VideoInfo)
help(sv.VideoSink)
```
