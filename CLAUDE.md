# Clack Development Guide

## Commands
- Run script: `python3 <script_name>.py [arguments]`
- Main display control: `curl --data-urlencode "bitmap@filename" http://localhost:8080/clack/`
- Scroll text: `python3 scroll.py "Your message"`
- Scroll text with custom font: `python3 scroll.py --font <bdf_font_file> "Your message"`
- Interactive typing: `python3 typewriter.py [--font <bdf_font_file>]`

## Code Style
- Indentation: 4 spaces
- Line length: ~80 characters
- Functions have docstrings with """ triple quotes """
- Variable naming: snake_case
- Class naming: CamelCase
- Constants in UPPERCASE
- Error handling: Use meaningful ValueError with clear messages

## Project Structure
- Bitmap display size: 14x28 (WIDTH, HEIGHT)
- Font files in `/font/` directory
- Font height limited to 14 pixels maximum
- BDF fonts supported via bdflib
- Data format: numpy arrays with '.' for blank and 'x' for filled pixels