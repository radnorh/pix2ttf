pix2ttf
=======
Font atlas to TTF converter.

Usage
-----
```
usage: pix2ttf.py [-h] -a ATLAS -l LAYOUT -o OUTPUT

Converts font atlas to TTF.

options:
  -h, --help           show this help message and exit
  -a, --atlas ATLAS    atlas image file
  -l, --layout LAYOUT  atlas layout file (JSON)
  -o, --output OUTPUT  output file (TTF)
```

Layout format
-------------
```js
{
    "name": {
        "family": "PixelFont",
        "style": "Regular"
    },

    "tile": { "w": 5, "h": 9 },
    "border": { "w": 1, "h": 1 }, // optional, default — { "w": 0, "h": 0 }
    "offset": { "x": 1, "y": 1 }, // optional, default — { "x": 0, "y": 0 }

    "color": "#000000", // optional, default — "#000000"
    "pixel_size": 128,  // optional, default — 128
    "baseline": 1,      // optional, default — 0
    "monospace": false, // optional, default — false
    "spacing": 1,       // optional, default — 1

    "glyphs": [
        " !\"#$%&'()*+,-./",
        "0123456789:;<=>?",
        "@ABCDEFGHIJKLMNO",
        "PQRSTUVWXYZ[\\]^_",
        "`abcdefghijklmno",
        "pqrstuvwxyz{|}~∎"
    ],

    "hide": " " // optional, default — ""
}
```

Demo
----
```sh
./pix2ttf.py -a 5x9.png -l layout.json -o font.ttf 
```
