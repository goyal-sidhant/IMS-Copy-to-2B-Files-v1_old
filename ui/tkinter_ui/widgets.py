# ui/tkinter_ui/widgets.py
"""Custom widget helpers for Tkinter UI."""

from tkinter import ttk
from typing import Callable, Optional

def create_labeled_frame(parent, text: str, padding: int = 10) -> ttk.LabelFrame:
    """Create a labeled frame with standard padding."""
    frame = ttk.LabelFrame(parent, text=text, padding=padding)
    return frame

def create_button(parent, text: str, command: Callable, 
                 style: Optional[str] = None) -> ttk.Button:
    """Create a button with standard configuration."""
    kwargs = {
        'text': text,
        'command': command
    }
    if style:
        kwargs['style'] = style
    
    return ttk.Button(parent, **kwargs)

def create_entry(parent, textvariable=None, width: int = 20, 
                state: str = "normal") -> ttk.Entry:
    """Create an entry widget with standard configuration."""
    kwargs = {
        'width': width,
        'state': state
    }
    if textvariable:
        kwargs['textvariable'] = textvariable
    
    return ttk.Entry(parent, **kwargs)

def create_combobox(parent, textvariable=None, values=None, 
                   width: int = 10, state: str = "readonly") -> ttk.Combobox:
    """Create a combobox with standard configuration."""
    kwargs = {
        'width': width,
        'state': state
    }
    if textvariable:
        kwargs['textvariable'] = textvariable
    if values:
        kwargs['values'] = values
    
    return ttk.Combobox(parent, **kwargs)