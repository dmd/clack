#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy",
#   "requests",
# ]
# ///

import numpy as np
import sys
import curses
from clack import blank_screen, clack_post, WIDTH, HEIGHT

class ClackTuiEditor:
    """A simple TUI editor for the Clack display using curses."""
    
    def __init__(self, screen):
        self.screen = screen
        self.data = blank_screen(HEIGHT, WIDTH)  # Initial blank screen
        self.cursor_x = 0
        self.cursor_y = 0
        self.is_rotated = False
        self.pixel_width = 2  # Each pixel is 2 characters wide
        self.is_drawing = False  # Track if mouse button is down
        self.draw_mode = None  # 'draw' or 'erase'
        
        # Set up colors
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_WHITE)  # For on pixels
        curses.init_pair(2, curses.COLOR_WHITE, curses.COLOR_BLACK)  # For off pixels
        curses.init_pair(3, curses.COLOR_GREEN, curses.COLOR_BLACK)  # For status
        
        # Hide cursor
        curses.curs_set(0)
        
        # Enable mouse support
        try:
            # Get all mouse events (press, release, movement, etc.)
            curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
        except Exception as e:
            pass  # Terminal might not support mouse tracking
        
        # No delay for input
        self.screen.nodelay(0)
        
        # Save grid area
        self.grid_start_y = 2  # Where the grid starts (after header)
        
    def run(self):
        """Main application loop."""
        while True:
            # Get current dimensions
            height, width = self.data.shape
            
            # Clear screen
            self.screen.clear()
            
            # Draw status line
            status = "Clack Display Editor | Click & Drag: Draw | Arrow keys: Move | Space: Toggle | c: Clear | r: Rotate | h: Flip H | v: Flip V | q: Quit"
            self.screen.addstr(0, 0, status[:curses.COLS-1], curses.color_pair(3))
            
            # Draw grid
            for y in range(height):
                for x in range(width):
                    # Check pixel state
                    is_on = self.data[y, x] == b'x'
                    
                    # Draw pixel - use blocks for better visibility
                    char = "█" if is_on else "░"
                    color = curses.color_pair(1) if is_on else curses.color_pair(2)
                    
                    # Add highlighting for cursor position
                    if y == self.cursor_y and x == self.cursor_x:
                        color |= curses.A_REVERSE
                        
                    # Draw pixel at position
                    try:
                        self.screen.addstr(y + self.grid_start_y, x * self.pixel_width, char, color)
                        self.screen.addstr(y + self.grid_start_y, x * self.pixel_width + 1, char, color)  # Double width for better visibility
                    except curses.error:
                        # Skip if we hit the edge of the screen
                        pass
            
            # Show dimensions
            dim_text = f"Grid size: {width} x {height}"
            try:
                self.screen.addstr(height + self.grid_start_y + 1, 0, dim_text, curses.color_pair(3))
            except curses.error:
                pass
            
            # Show key help
            help_text = "Move: ↑↓←→ | Toggle: Space/Click | Clear: c | Rotate: r | Flip H/V: h/v | Quit: q"
            try:
                self.screen.addstr(height + self.grid_start_y + 2, 0, help_text, curses.color_pair(3))
            except curses.error:
                pass
            
            # Refresh the screen
            self.screen.refresh()
            
            # Get user input
            event = self.screen.getch()
            
            # Handle mouse events
            if event == curses.KEY_MOUSE:
                try:
                    _, mouse_x, mouse_y, _, button_state = curses.getmouse()
                    
                    # Check if the click is within the grid
                    if mouse_y >= self.grid_start_y and mouse_y < self.grid_start_y + height:
                        grid_y = mouse_y - self.grid_start_y
                        grid_x = mouse_x // self.pixel_width
                        
                        # Check if the coordinates are valid
                        if 0 <= grid_y < height and 0 <= grid_x < width:
                            # Move cursor to the clicked position
                            self.cursor_y = grid_y
                            self.cursor_x = grid_x
                            
                            # Check button state
                            if button_state & curses.BUTTON1_PRESSED:
                                # Button down - start drawing
                                self.is_drawing = True
                                
                                # Determine draw mode from first click
                                if self.draw_mode is None:
                                    if self.data[grid_y, grid_x] == b'.':
                                        self.draw_mode = 'draw'  # Was off, turn on
                                    else:
                                        self.draw_mode = 'erase'  # Was on, turn off
                                
                                # Apply draw mode to the current pixel
                                if self.draw_mode == 'draw':
                                    self.data[grid_y, grid_x] = b'x'
                                else:
                                    self.data[grid_y, grid_x] = b'.'
                                
                                self.post_to_display()
                                
                            elif button_state & curses.BUTTON1_RELEASED:
                                # Button up - stop drawing
                                self.is_drawing = False
                                self.draw_mode = None
                                
                            elif self.is_drawing and (button_state & curses.REPORT_MOUSE_POSITION):
                                # Mouse is moving while button is down - continue drawing
                                if self.draw_mode == 'draw':
                                    if self.data[grid_y, grid_x] != b'x':
                                        self.data[grid_y, grid_x] = b'x'
                                        self.post_to_display()
                                else:  # erase mode
                                    if self.data[grid_y, grid_x] != b'.':
                                        self.data[grid_y, grid_x] = b'.'
                                        self.post_to_display()
                except Exception as e:
                    # Show error if mouse handling fails
                    try:
                        self.screen.addstr(height + self.grid_start_y + 3, 0, f"Mouse error: {e}", curses.color_pair(3))
                        self.screen.refresh()
                    except:
                        pass
            
            # Handle keyboard input
            elif event == ord('q'):
                break
            elif event == curses.KEY_UP and self.cursor_y > 0:
                self.cursor_y -= 1
            elif event == curses.KEY_DOWN and self.cursor_y < height - 1:
                self.cursor_y += 1
            elif event == curses.KEY_LEFT and self.cursor_x > 0:
                self.cursor_x -= 1
            elif event == curses.KEY_RIGHT and self.cursor_x < width - 1:
                self.cursor_x += 1
            elif event == ord(' '):
                # Toggle pixel
                self.toggle_pixel(self.cursor_y, self.cursor_x)
            elif event == ord('c'):
                # Clear grid
                self.clear_grid()
            elif event == ord('r'):
                # Rotate display
                self.rotate_display()
            elif event == ord('h'):
                # Flip horizontal
                self.flip_horizontal()
            elif event == ord('v'):
                # Flip vertical
                self.flip_vertical()
    
    def toggle_pixel(self, y, x):
        """Toggle a pixel and update the display."""
        if self.data[y, x] == b'.':
            self.data[y, x] = b'x'
        else:
            self.data[y, x] = b'.'
        self.post_to_display()
                
    def clear_grid(self):
        """Clear the entire grid."""
        height, width = self.data.shape
        self.data = blank_screen(height, width)
        self.post_to_display()
        
    def rotate_display(self):
        """Rotate the display 90 degrees."""
        # Transpose the data
        self.data = np.transpose(self.data)
        
        # Update cursor position to stay within bounds
        height, width = self.data.shape
        self.cursor_x = min(self.cursor_x, width - 1)
        self.cursor_y = min(self.cursor_y, height - 1)
        
        self.post_to_display()
        
    def flip_horizontal(self):
        """Flip the display horizontally."""
        for y in range(self.data.shape[0]):
            self.data[y] = self.data[y][::-1]
        self.post_to_display()
        
    def flip_vertical(self):
        """Flip the display vertically."""
        self.data = self.data[::-1]
        self.post_to_display()
        
    def post_to_display(self):
        """Post the current state to the clack display."""
        try:
            # Create a rotated version of the screen for posting to match the physical display
            rotated_screen = np.rot90(self.data, k=2)  # Rotate 180 degrees
            screen_bytes = b'\n'.join([b''.join(row) for row in rotated_screen])
            clack_post(screen_bytes)
        except Exception as e:
            # Show error at the bottom of the screen
            try:
                self.screen.addstr(self.data.shape[0] + self.grid_start_y + 3, 0, f"Error: {e}", curses.color_pair(3) | curses.A_BOLD)
                self.screen.refresh()
            except:
                pass

def main():
    """Initialize curses and run the application."""
    try:
        # Initialize curses
        curses.wrapper(lambda stdscr: ClackTuiEditor(stdscr).run())
    except Exception as e:
        print(f"Error running the application: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()