# Starry Night — ASCII Art

A procedural animated ASCII interpretation of Vincent van Gogh’s *The Starry Night*, built with Python, Pygame and NumPy.

## Features

- Animated swirling sky and glowing stars
- Layered mountains, village lights and a cypress silhouette
- Directional ASCII strokes and dynamic color gradients
- Procedural rendering without external image assets

## Getting started

Use Python 3.11–3.13 and run these commands from the `starry-night` directory:

```bash
python -m pip install -r requirements.txt
python main.py
```

## Controls

- **Esc** — exit the animation

## How it works

NumPy computes coordinate grids, swirl transformations, color ramps and brightness-based glyph selection. Pygame renders the resulting characters and colors in a window, targeting 30 FPS.

## Creative coding

Part of the **pythonwsumy** creative coding collection.

Instagram: [@pythonwsumy](https://www.instagram.com/pythonwsumy/)
