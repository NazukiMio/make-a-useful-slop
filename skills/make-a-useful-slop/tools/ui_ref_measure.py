#!/usr/bin/env python3
"""Zero-dependency PNG pixel sampler, WCAG contrast checker, box-ratio scaler, and downscaler."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median
import struct
import sys
import zlib

PNG_SIG = b'\x89PNG\r\n\x1a\n'


def _paeth(a, b, c):
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_scanline(ftype, raw, prev, bpp):
    n = len(raw)
    out = bytearray(n)
    if ftype == 0:
        out[:] = raw
    elif ftype == 1:
        for i in range(n):
            left = out[i - bpp] if i >= bpp else 0
            out[i] = (raw[i] + left) & 0xFF
    elif ftype == 2:
        for i in range(n):
            up = prev[i] if prev else 0
            out[i] = (raw[i] + up) & 0xFF
    elif ftype == 3:
        for i in range(n):
            left = out[i - bpp] if i >= bpp else 0
            up = prev[i] if prev else 0
            out[i] = (raw[i] + ((left + up) >> 1)) & 0xFF
    elif ftype == 4:
        for i in range(n):
            left = out[i - bpp] if i >= bpp else 0
            up = prev[i] if prev else 0
            up_left = prev[i - bpp] if (prev and i >= bpp) else 0
            out[i] = (raw[i] + _paeth(left, up, up_left)) & 0xFF
    else:
        raise ValueError(f'Unsupported PNG filter type {ftype}')
    return out


def read_png(path):
    """Read an 8-bit non-interlaced PNG into (width, height, rgba_bytes)."""
    data = Path(path).read_bytes()
    if len(data) < 33 or data[:8] != PNG_SIG:
        raise ValueError(f'Not a valid PNG file: {path}')
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    saw_ihdr = False
    plte = b''
    trns = b''
    idat = bytearray()
    while pos + 8 <= len(data):
        length, ctype = struct.unpack('>I4s', data[pos:pos + 8])
        pos += 8
        chunk = data[pos:pos + length]
        pos += length + 4  # skip CRC
        if len(chunk) != length:
            raise ValueError(f'Truncated PNG chunk {ctype!r}')
        if ctype == b'IHDR':
            width, height, bit_depth, color_type, comp, flt, interlace = struct.unpack('>IIBBBBB', chunk)
            if comp != 0 or flt != 0 or interlace != 0 or bit_depth != 8:
                raise ValueError(f'Unsupported PNG format (depth={bit_depth}, interlace={interlace})')
            saw_ihdr = True
        elif ctype == b'PLTE':
            plte = chunk
        elif ctype == b'tRNS':
            trns = chunk
        elif ctype == b'IDAT':
            idat.extend(chunk)
        elif ctype == b'IEND':
            break
    if not saw_ihdr or width <= 0 or height <= 0:
        raise ValueError(f'Missing IHDR in PNG: {path}')

    channels_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in channels_map:
        raise ValueError(f'Unsupported PNG color type {color_type}')
    bpp = channels_map[color_type]
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    expected = (stride + 1) * height
    if len(raw) < expected:
        raise ValueError(f'Decompressed PNG data too short ({len(raw)} < {expected})')

    rgba = bytearray(width * height * 4)
    prev = None
    in_off = 0
    out_off = 0
    for _ in range(height):
        ftype = raw[in_off]
        in_off += 1
        scan = _unfilter_scanline(ftype, raw[in_off:in_off + stride], prev, bpp)
        in_off += stride
        prev = scan
        if color_type == 6:
            rgba[out_off:out_off + width * 4] = scan
            out_off += width * 4
        elif color_type == 2:
            for x in range(width):
                si = x * 3
                rgba[out_off] = scan[si]
                rgba[out_off + 1] = scan[si + 1]
                rgba[out_off + 2] = scan[si + 2]
                rgba[out_off + 3] = 255
                out_off += 4
        elif color_type == 0:
            for x in range(width):
                g = scan[x]
                rgba[out_off] = g
                rgba[out_off + 1] = g
                rgba[out_off + 2] = g
                rgba[out_off + 3] = 255
                out_off += 4
        elif color_type == 4:
            for x in range(width):
                si = x * 2
                g = scan[si]
                rgba[out_off] = g
                rgba[out_off + 1] = g
                rgba[out_off + 2] = g
                rgba[out_off + 3] = scan[si + 1]
                out_off += 4
        elif color_type == 3:
            for x in range(width):
                idx = scan[x]
                pi = idx * 3
                if pi + 2 < len(plte):
                    rgba[out_off] = plte[pi]
                    rgba[out_off + 1] = plte[pi + 1]
                    rgba[out_off + 2] = plte[pi + 2]
                else:
                    rgba[out_off] = rgba[out_off + 1] = rgba[out_off + 2] = 0
                rgba[out_off + 3] = trns[idx] if idx < len(trns) else 255
                out_off += 4
    return width, height, bytes(rgba)


def _png_chunk(ctype, payload):
    crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
    return struct.pack('>I', len(payload)) + ctype + payload + struct.pack('>I', crc)


def write_png(path, width, height, rgba_bytes):
    """Write 8-bit RGBA bytes to a PNG file using pure Python stdlib."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stride = width * 4
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        src_start = y * stride
        dst_start = y * (stride + 1)
        raw[dst_start] = 0
        raw[dst_start + 1:dst_start + 1 + stride] = rgba_bytes[src_start:src_start + stride]
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    comp = zlib.compress(bytes(raw), level=6)
    out_path.write_bytes(PNG_SIG + _png_chunk(b'IHDR', ihdr) + _png_chunk(b'IDAT', comp) + _png_chunk(b'IEND', b''))


def resize_png_to_width(src_path, dst_path, target_width):
    """Downscale or resize a PNG cleanly to target_width keeping aspect ratio."""
    w, h, rgba = read_png(src_path)
    tw = max(1, int(target_width))
    if w == tw:
        write_png(dst_path, w, h, rgba)
        return w, h
    th = max(1, int(round(h * (tw / float(w)))))
    out = bytearray(tw * th * 4)
    sx_ratio = w / float(tw)
    sy_ratio = h / float(th)
    for dy in range(th):
        y0 = int(math.floor(dy * sy_ratio))
        y1 = min(h, max(y0 + 1, int(math.ceil((dy + 1) * sy_ratio))))
        for dx in range(tw):
            x0 = int(math.floor(dx * sx_ratio))
            x1 = min(w, max(x0 + 1, int(math.ceil((dx + 1) * sx_ratio))))
            sr = sg = sb = sa = cnt = 0
            for py in range(y0, y1):
                row_base = py * w * 4
                for px in range(x0, x1):
                    idx = row_base + px * 4
                    sr += rgba[idx]
                    sg += rgba[idx + 1]
                    sb += rgba[idx + 2]
                    sa += rgba[idx + 3]
                    cnt += 1
            di = (dy * tw + dx) * 4
            out[di] = sr // cnt
            out[di + 1] = sg // cnt
            out[di + 2] = sb // cnt
            out[di + 3] = sa // cnt
    write_png(dst_path, tw, th, bytes(out))
    return tw, th


def _rel_luminance(rgb):
    def ch(v):
        c = v / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def contrast_ratio(rgb_a, rgb_b):
    la = _rel_luminance(rgb_a)
    lb = _rel_luminance(rgb_b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _rgb_to_hex(rgb):
    return f'#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}'


def _parse_named_rect(spec):
    if '=' not in spec:
        raise ValueError(f'Expected name=x,y,w,h, got: {spec}')
    name, coords = spec.split('=', 1)
    parts = [int(p.strip()) for p in coords.split(',')]
    if len(parts) != 4:
        raise ValueError(f'Expected 4 integers x,y,w,h in {spec}')
    return name.strip(), tuple(parts)


def extract_palette(width, height, rgba, count=8):
    step = max(1, int(math.sqrt((width * height) / 12000.0)))
    buckets = Counter()
    bucket_samples = {}
    total = 0
    for y in range(0, height, step):
        row = y * width * 4
        for x in range(0, width, step):
            idx = row + x * 4
            if rgba[idx + 3] < 20:
                continue
            r, g, b = rgba[idx], rgba[idx + 1], rgba[idx + 2]
            key = (r >> 4, g >> 4, b >> 4)
            buckets[key] += 1
            bucket_samples.setdefault(key, []).append((r, g, b))
            total += 1
    out = []
    if total == 0:
        return out
    for key, cnt in buckets.most_common(max(1, count)):
        pts = bucket_samples[key]
        med = (int(median(p[0] for p in pts)), int(median(p[1] for p in pts)), int(median(p[2] for p in pts)))
        out.append({'hex': _rgb_to_hex(med), 'ratio': round(cnt / float(total), 4)})
    return out


def extract_edge_background(width, height, rgba):
    pts = []
    band = min(4, max(1, min(width, height) // 10))
    step = max(1, width // 60)
    for y in range(height):
        in_y_band = y < band or y >= height - band
        for x in range(0, width, step if in_y_band else max(1, width - band)):
            if not in_y_band and band <= x < width - band:
                continue
            idx = (y * width + x) * 4
            if rgba[idx + 3] >= 128:
                pts.append((rgba[idx], rgba[idx + 1], rgba[idx + 2]))
    if not pts:
        return ''
    med = (int(median(p[0] for p in pts)), int(median(p[1] for p in pts)), int(median(p[2] for p in pts)))
    return _rgb_to_hex(med)


def sample_region(width, height, rgba, rect):
    rx, ry, rw, rh = rect
    x0 = max(0, min(width - 1, rx))
    y0 = max(0, min(height - 1, ry))
    x1 = max(x0 + 1, min(width, rx + max(1, rw)))
    y1 = max(y0 + 1, min(height, ry + max(1, rh)))
    opaque = []
    any_px = []
    for y in range(y0, y1):
        row = y * width * 4
        for x in range(x0, x1):
            idx = row + x * 4
            rgb = (rgba[idx], rgba[idx + 1], rgba[idx + 2])
            any_px.append(rgb)
            if rgba[idx + 3] >= 20:
                opaque.append(rgb)
    pts = opaque or any_px
    med = (int(median(p[0] for p in pts)), int(median(p[1] for p in pts)), int(median(p[2] for p in pts)))
    return {
        'hex': _rgb_to_hex(med),
        'rgb': list(med),
        'luminance': round(_rel_luminance(med), 4),
        'pixel_count': len(pts),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='Zero-dependency reference PNG palette, contrast & box sampler.')
    parser.add_argument('image', help='Path to reference PNG screenshot or artwork')
    parser.add_argument('--palette', type=int, default=8, help='Number of dominant palette swatches (default 8)')
    parser.add_argument('--sample', action='append', default=[], help='Sample region as name=x,y,w,h')
    parser.add_argument('--box', action='append', default=[], help='Measure box proportions as name=x,y,w,h')
    parser.add_argument('--css-width', type=int, default=0, help='Optional logical CSS viewport width for Retina scaling')
    parser.add_argument('--thumb-width', type=int, default=0, help='Optional thumbnail output width')
    parser.add_argument('--out-thumb', default='', help='Output PNG path when --thumb-width is set')
    args = parser.parse_args(argv)

    try:
        w, h, rgba = read_png(args.image)
        samples = {}
        for spec in args.sample:
            name, rect = _parse_named_rect(spec)
            samples[name] = sample_region(w, h, rgba, rect)
        boxes = {}
        scale = (args.css_width / float(w)) if args.css_width > 0 else 1.0
        for spec in args.box:
            name, (bx, by, bw, bh) = _parse_named_rect(spec)
            entry = {
                'px': {'x': bx, 'y': by, 'w': bw, 'h': bh},
                'x_pct': round(bx * 100.0 / w, 2),
                'y_pct': round(by * 100.0 / h, 2),
                'w_pct': round(bw * 100.0 / w, 2),
                'h_pct': round(bh * 100.0 / h, 2),
            }
            if args.css_width > 0:
                entry['css'] = {
                    'x': round(bx * scale, 1),
                    'y': round(by * scale, 1),
                    'w': round(bw * scale, 1),
                    'h': round(bh * scale, 1),
                }
            boxes[name] = entry
    except (OSError, ValueError, zlib.error, struct.error) as exc:
        print(f'[ui-ref-measure] {exc}', file=sys.stderr)
        return 1

    contrast_pairs = {}
    snames = list(samples.keys())
    for i in range(len(snames)):
        for j in range(i + 1, len(snames)):
            a, b = snames[i], snames[j]
            contrast_pairs[f'{a}/{b}'] = contrast_ratio(samples[a]['rgb'], samples[b]['rgb'])

    thumb_info = None
    if args.thumb_width > 0 and args.out_thumb:
        tw, th = resize_png_to_width(args.image, args.out_thumb, args.thumb_width)
        thumb_info = {'path': str(args.out_thumb), 'width': tw, 'height': th}

    out = {
        'image': str(args.image),
        'width': w,
        'height': h,
        'edge_background_hex': extract_edge_background(w, h, rgba),
        'palette': extract_palette(w, h, rgba, count=args.palette),
        'samples': samples,
        'contrast_pairs': contrast_pairs,
        'boxes': boxes,
    }
    if thumb_info is not None:
        out['thumbnail'] = thumb_info
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
