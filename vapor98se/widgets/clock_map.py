"""Indexed-color, orthographic Earth for the maximized Date and Time card."""
import json
from datetime import timezone
from functools import lru_cache
from math import cos, pi, radians, sin
from pathlib import Path
import random

import cairo
import numpy as np

import display_type as font
from display_controls import BLACK, WHITE, rect


@lru_cache(maxsize=1)
def atlas():
    """Draw the geographic vectors once, as a lookup table for the projection."""
    data = json.loads(Path(__file__).with_name("clock_atlas.json").read_bytes())
    sheet = cairo.ImageSurface(cairo.FORMAT_A8, 4320, 2160)
    pen = cairo.Context(sheet)
    pen.set_antialias(cairo.ANTIALIAS_NONE)
    pen.set_operator(cairo.OPERATOR_SOURCE)
    pen.set_line_width(1.6)
    for layer, code in (("land", 1), ("water", 0), ("borders", 2)):
        for line in data[layer]:
            pen.move_to(*line[:2])
            for x, y in zip(line[2::2], line[3::2]):
                pen.line_to(x, y)
            if layer != "borders":
                pen.close_path()
                pen.set_source_rgba(0, 0, 0, code/255)
                pen.fill_preserve()
                pen.set_source_rgba(0, 0, 0, 3/255)
            else:
                pen.set_source_rgba(0, 0, 0, code/255)
            pen.stroke()
    sheet.flush()
    return np.frombuffer(sheet.get_data(), dtype=np.uint8).reshape(2160, 4320), data["cities"]


def sun(when):
    """Approximate solar declination and longitude, in radians, for shading."""
    utc = when.astimezone(timezone.utc)
    day = utc.timetuple().tm_yday
    hours = utc.hour + utc.minute/60
    phase = 2*pi*(day-81)/365
    correction = 9.87*sin(2*phase) - 7.53*cos(phase) - 1.5*sin(phase)
    return radians(23.44*sin(phase)), radians(180 - 15*hours - correction/4)


def project(lat, lon, view):
    """Project a point onto the disc. The last component is front visibility."""
    a, b = map(radians, view)
    phi, delta = radians(lat), radians(lon)-b
    return (cos(phi)*sin(delta), sin(a)*cos(phi)*cos(delta)-cos(a)*sin(phi),
            sin(a)*sin(phi)+cos(a)*cos(phi)*cos(delta))


# Each row runs from midnight through dusk to daylight. Stipple between
# swatches, as in an indexed-color atlas, instead of a continuous shader.
PALETTE = np.array([
    [0x020822, 0x061349, 0x092580, 0x103CA4, 0x1659C3, 0x2677CE, 0x318BDB],
    [0x0D2241, 0x143850, 0x18606C, 0x258577, 0x3DA171, 0x63B36B, 0x8AC578],
    [0x172E4D, 0x23485F, 0x155765, 0x116256, 0x1F7357, 0x308251, 0x40955C],
    [0x245597, 0x347AB4, 0x3DA5CB, 0x50D4D5, 0x84E5D8, 0xB1F6DC, 0xDAFCD5],
    [0x142953, 0x2A4674, 0x4D789C, 0x82ACC7, 0xB0D5E6, 0xD7ECEF, 0xF5FFFF],
], dtype=np.uint32)
DITHER = np.array([[0, 8, 2, 10], [12, 4, 14, 6],
                   [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16


def earth(cr, radius, view, sunlight):
    """Inverse map into a Cairo RGB24 surface. Use one sample per display pixel."""
    world, cities = atlas()
    size = 2*radius+1
    image = cairo.ImageSurface(cairo.FORMAT_RGB24, size, size)
    pixels = np.frombuffer(image.get_data(), dtype=np.uint32).reshape(size, size)
    a, b = map(radians, view)
    declination, noon = sunlight
    x = (np.arange(size, dtype=np.float32)-radius)/radius
    # Work a few scanlines at a time to keep peak memory small on the VM.
    for start in range(0, size, 96):
        y = -x[start:start+96, None]
        depth = np.sqrt(np.maximum(0, 1-x*x-y*y))
        phi = np.arcsin(np.clip(y*cos(a) + depth*sin(a), -1, 1))
        lam = b + np.arctan2(x, depth*cos(a) - y*sin(a))
        lat, lon = np.degrees(phi), np.degrees(lam)
        u = ((180+lon)*12).astype(int) % 4320
        v = np.clip(((90-lat)*12).astype(int), 0, 2159)
        land = world[v, u]
        land[(land == 1) & ((lat < -66) | (lat > 70))] = 4
        light = sin(declination)*np.sin(phi) + cos(declination)*np.cos(phi)*np.cos(lam-noon)
        # Let the unlit hemisphere retain its outlines. A thin twilight band
        # separates the two palettes; the rest of the disc is flat color.
        tone = np.clip(light*6 + 1.9, 0, 3.1) + np.maximum(0, light)*2.9
        stipple = DITHER[np.arange(len(y))[:, None] % 4, np.arange(size) % 4]
        color = PALETTE[land, np.minimum(6, (tone+stipple).astype(int))]
        grid = (np.abs(np.sin(phi*12)) < 5/radius) | (np.abs(np.sin(lam*12)) < 5/radius)
        color[grid & (stipple < .5)] |= 0x29405A
        pixels[start:start+len(y)] = color
    image.mark_dirty()
    cr.save()
    cr.arc(0, 0, radius, 0, 2*pi)
    cr.clip()
    cr.set_source_surface(image, -radius, -radius)
    cr.paint()
    cr.restore()
    return cities


def space(cr, width, height):
    rect(cr, 0, 0, width, height, 0x000311)
    rng = random.Random(1997)
    for i in range(width*height//480):
        x, y = rng.randrange(width), rng.randrange(height)
        if i % 63 == 0:
            rect(cr, x-2, y, 5, 1, 0x4866A8)
            rect(cr, x, y-2, 1, 5, 0x4866A8)
            rect(cr, x, y, 1, 1, WHITE)
        else:
            rect(cr, x, y, 1, 1, rng.choice((0x1B3054, 0x445F85, 0x8092B8, 0xC7E5EE)))


def city_lights(cr, cities, view, radius, sunlight, pin):
    declination, noon = sunlight
    rng = random.Random(98)
    labels = []
    for lon, lat, population, name in cities:
        u, v, depth = project(lat, lon, view)
        if depth < .08:
            continue
        x, y = round(radius*u), round(radius*v)
        night = sin(declination)*sin(radians(lat)) + cos(declination)*cos(radians(lat))*cos(radians(lon)-noon) < 0
        if night:
            spread = min(5, max(1, int(population**.5 * radius/240000)))
            for _ in range(spread*2):
                rect(cr, x+rng.randint(-spread,spread), y+rng.randint(-spread,spread),
                     1, 1, rng.choice((0xFFB74F, 0xFFEA90, 0xFFF4BC)))
        if not name or depth < .43 or len(labels) >= radius//27:
            continue
        if abs(x-pin[0]) < 108 and abs(y-pin[1]) < 52:
            continue
        tx = x+5 if x < 0 else x-5-font.width(name)
        ty = y-6
        left, right = min(x, tx), max(x, tx+font.width(name))
        if any(abs(y-b) < 30 and left < end+26 and right > start-26
               for start, end, b in labels):
            continue
        labels.append((left, right, y))
        rect(cr, x-2, y-2, 5, 5, 0x06102A)
        rect(cr, x-1, y-1, 3, 3, 0xFFFFA0)
        for dx, dy in ((1, 1), (0, -1), (-1, 0), (1, 0), (0, 1)):
            font.draw(cr, name, tx+dx, ty+dy, 0x06102A)
        font.draw(cr, name, tx, ty, WHITE)


def marker(cr, x, y, name):
    width = font.width(name)+16
    left = x-width//2
    rect(cr, x-1, y-24, 3, 24, BLACK)
    rect(cr, x, y-24, 1, 24, 0xFFFFBF)
    rect(cr, left+2, y-43, width, 22, BLACK)
    rect(cr, left, y-45, width, 22, BLACK)
    rect(cr, left+1, y-44, width-2, 20, 0xFFFFDB)
    font.draw(cr, name, left+8, y-39)
    for r, color in ((7, BLACK), (6, WHITE), (5, 0xAB0000), (4, 0xFF2323)):
        cr.set_source_rgb((color>>16)/255, ((color>>8)&255)/255, (color&255)/255)
        cr.arc(x+.5, y+.5, r, 0, 2*pi)
        cr.fill()
    rect(cr, x-2, y-2, 2, 2, WHITE)


def render(width, height, name, location, now):
    """Cache the finished chart in the calling card between five-minute ticks."""
    image = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    cr = cairo.Context(image)
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    space(cr, width, height)
    # Fixed-offset zones have no representative city. Center their standard
    # meridian but do not draw a fictitious location pin.
    lat, lon = location or (0, now.utcoffset().total_seconds()/240)
    view = (lat*.86, lon)
    radius = max(1, int(min(width, height)*.452))
    cr.translate(width//2, height//2)
    for pad, blue in ((7, 0x061435), (5, 0x102862), (3, 0x2357A3), (1, 0x6FCCFF)):
        cr.set_source_rgb((blue>>16)/255, ((blue>>8)&255)/255, (blue&255)/255)
        cr.arc(0, 0, radius+pad, 0, 2*pi)
        cr.fill()
    daylight = sun(now)
    cities = earth(cr, radius, view, daylight)
    x, y, _ = project(lat, lon, view)
    pin = round(x*radius), round(y*radius)
    city_lights(cr, cities, view, radius, daylight, pin)
    if location:
        marker(cr, *pin, name.rsplit("/", 1)[-1].replace("_", " "))
    return image
