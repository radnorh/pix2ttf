#!/usr/bin/env python3

from PIL import Image
from PIL import ImageColor

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

import argparse
import json

class Converter:
    def __init__(self, atlas, layout, output):
        with open(layout, "r", encoding="utf-8") as file:
            data = json.load(file)

        self._tile_w     = data["tile"]["w"]
        self._tile_h     = data["tile"]["h"]
        self._border_w   = data.get("border", {}).get("w", 0)
        self._border_h   = data.get("border", {}).get("h", 0)
        self._offset_x   = data.get("offset", {}).get("x", 0)
        self._offset_y   = data.get("offset", {}).get("y", 0)
        self._color      = ImageColor.getcolor(data.get("color", "#000000"), "RGBA")
        self._pixel_size = data.get("pixel_size", 128)
        self._monospace  = data.get("monospace", False)
        self._glyphs     = data["glyphs"]
        self._spacing    = data.get("spacing", 1) * self._pixel_size
        self._upm        = self._tile_h * self._pixel_size
        self._advance    = self._tile_w * self._pixel_size
        self._descent    = -data.get("baseline", 0) * self._pixel_size
        self._ascent     = self._upm + self._descent
        self._family     = data["name"]["family"]
        self._style      = data["name"]["style"]
        self._hide       = data.get("hide", "")
        self._atlas      = Image.open(atlas).convert("RGBA").load()
        self._output     = output

    def _get_edge_dir(self, edge):
        (x0, y0), (x1, y1) = edge
        dx, dy = x1 - x0, y1 - y0
        return ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))

    def _find_next_edge(self, edges, point, prev_dir):
        fallback = None
        for i, edge in enumerate(edges):
            if edge[0] != point:
                continue

            dir = self._get_edge_dir(edge)
            if prev_dir[0] * dir[1] - prev_dir[1] * dir[0] > 0:
                return i

            fallback = i

        return fallback

    def _extract_contour(self, edges):
        contour = [*edges.pop()]

        while edges and contour[0] != contour[-1]:
            prev_dir = self._get_edge_dir(contour[-2:])
            index = self._find_next_edge(edges, contour[-1], prev_dir)
            assert index is not None
            edge = edges.pop(index)

            if self._get_edge_dir(contour[-2:]) == self._get_edge_dir(edge):
                contour[-1] = edge[1]
            else:
                contour.append(edge[1])

        assert contour[0] == contour[-1]
        contour.pop()

        if self._get_edge_dir((contour[-1], contour[0])) == self._get_edge_dir(contour[:2]):
            contour.pop(0)

        return contour

    def _is_glyph_pixel(self, position, atlas_x, atlas_y):
        (position_x, position_y) = position
        return (
            0 <= position_x <= self._tile_w - 1 and
            0 <= position_y <= self._tile_h - 1 and
            self._atlas[position_x + atlas_x, position_y + atlas_y] == self._color
        )

    def _glyph_pixels(self, check_set, atlas_x, atlas_y):
        for y in range(self._tile_h):
            for x in range(self._tile_w):
                position = (x, y)
                if self._is_glyph_pixel(position, atlas_x, atlas_y) and position not in check_set:
                    yield position

    def _extract_contours(self, column, row):
        contours = []

        atlas_x = self._offset_x + column * (self._tile_w + self._border_w)
        atlas_y = self._offset_y + row    * (self._tile_h + self._border_h)

        check_set = set()
        for pivot in self._glyph_pixels(check_set, atlas_x, atlas_y):
            edges = []

            stack = [pivot]
            check_set.add(pivot)
            while stack:
                position_x, position_y = stack.pop()
                for (side_x, side_y), (x0, y0), (x1, y1) in (
                    ((-1,  0), (0, 1), (0, 0)),
                    (( 1,  0), (1, 0), (1, 1)),
                    (( 0, -1), (0, 0), (1, 0)),
                    (( 0,  1), (1, 1), (0, 1))
                ):
                    candidate = (position_x + side_x, position_y + side_y)
                    if not self._is_glyph_pixel(candidate, atlas_x, atlas_y):
                        x0 = (position_x + x0) * self._pixel_size
                        x1 = (position_x + x1) * self._pixel_size
                        y0 = self._ascent - (position_y + y0) * self._pixel_size
                        y1 = self._ascent - (position_y + y1) * self._pixel_size
                        edges.append(((x0, y0), (x1, y1)))
                    elif candidate not in check_set:
                        stack.append(candidate)
                        check_set.add(candidate)

            while edges:
                contours.append(self._extract_contour(edges))

        return contours

    def _build_glyphs(self):
        glyph_order = [".notdef"]
        char_map    = {}
        glyphs      = {".notdef": TTGlyphPen(None).glyph()}

        for row, string in enumerate(self._glyphs):
            for column, name in enumerate(string):
                glyph_order.append(name)
                char_map[ord(name)] = name

                pen = TTGlyphPen(None)
                for contour in self._extract_contours(column, row):
                    pen.moveTo(contour[0])
                    for point in contour[1:]:
                        pen.lineTo(point)
                    pen.closePath()

                glyphs[name] = pen.glyph()

        return glyph_order, char_map, glyphs

    def _build_metrics(self, glyf):
        metrics = {}

        if self._monospace:
            for name, glyph in glyf.items():
                metrics[name] = (self._advance + self._spacing, glyph.xMin)
        else:
            for name, glyph in glyf.items():
                metrics[name] = (glyph.xMax - glyph.xMin + self._spacing, 0)

        for name in self._hide:
            glyf[name] = TTGlyphPen(None).glyph()

        return metrics

    def run(self):
        glyph_order, char_map, glyphs = self._build_glyphs()

        fb = FontBuilder(self._upm, isTTF=True)
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap(char_map)
        fb.setupGlyf(glyphs)
        fb.setupHorizontalMetrics(self._build_metrics(fb.font["glyf"]))
        fb.setupHorizontalHeader(ascent=self._ascent, descent=self._descent)
        fb.setupOS2(sTypoAscender=self._ascent, sTypoDescender=self._descent, usWinAscent=self._ascent, usWinDescent=-self._descent)

        if self._monospace:
            fb.font["OS/2"].panose.bProportion = 9

        fb.setupPost(keepGlyphNames=False, isFixedPitch=int(self._monospace))
        fb.setupNameTable({"familyName": self._family, "styleName": self._style})
        fb.save(self._output)

def main():
    parser = argparse.ArgumentParser(description="Converts font atlas to TTF.")
    parser.add_argument("-a", "--atlas", help="atlas image file", required=True)
    parser.add_argument("-l", "--layout", help="atlas layout file (JSON)", required=True)
    parser.add_argument("-o", "--output", help="output file (TTF)", required=True)
    args = parser.parse_args()
    Converter(args.atlas, args.layout, args.output).run()

if __name__ == "__main__":
    main()
