#!/usr/bin/env python3
"""
GST Automation Tool Project Structure Generator
Creates the complete directory structure and empty files for the GST automation project.
"""

import os
import subprocess
import platform
from pathlib import Path

def create_project_structure():
    """Create the complete GST automation tool project structure."""
    
    # Define the project structure
    project_structure = {
        "gst_automation_tool": {
            "files": ["main.py", "config.py", "requirements.txt"],
            "subdirs": {
                "core": {
                    "files": [
                        "__init__.py",
                        "file_processor.py", 
                        "excel_handler.py",
                        "report_generator.py",
                        "chart_generator.py",
                        "analyzer.py",
                        "validators.py",
                        "models.py"
                    ]
                },
                "utils": {
                    "files": [
                        "__init__.py",
                        "file_utils.py",
                        "date_utils.py", 
                        "constants.py"
                    ]
                },
                "ui": {
                    "files": [
                        "__init__.py",
                        "base_ui.py",
                        "ui_factory.py"
                    ],
                    "subdirs": {
                        "tkinter_ui": {
                            "files": [
                                "__init__.py",
                                "main_window.py",
                                "widgets.py",
                                "dialogs.py"
                            ]
                        }
                    }
                }
            }
        }
    }
    
    def create_structure(base_path, structure):
        """Recursively create directories and files."""
        for name, content in structure.items():
            current_path = base_path / name
            
            # Create directory
            current_path.mkdir(parents=True, exist_ok=True)
            print(f"Created directory: {current_path}")
            
            # Create files in current directory
            if "files" in content:
                for file_name in content["files"]:
                    file_path = current_path / file_name
                    file_path.touch()
                    print(f"Created file: {file_path}")
            
            # Recursively create subdirectories
            if "subdirs" in content:
                create_structure(current_path, content["subdirs"])
    
    # Get the directory where this script is located
    current_dir = Path(__file__).parent
    
    # Create the project structure
    print("Creating GST Automation Tool project structure...")
    print(f"Base directory: {current_dir}")
    print("-" * 50)
    
    create_structure(current_dir, project_structure)
    
    print("-" * 50)
    print("Project structure created successfully!")
    print("\nProject tree:")
    print_tree(current_dir / "gst_automation_tool")

def open_folder(folder_path):
    """Open the folder in the system's default file manager."""
    try:
        system = platform.system()
        if system == "Windows":
            os.startfile(folder_path)
        elif system == "Darwin":  # macOS
            subprocess.run(["open", folder_path])
        elif system == "Linux":
            subprocess.run(["xdg-open", folder_path])
        else:
            print(f"Cannot auto-open folder on {system}. Please navigate to: {folder_path}")
            return False
        return True
    except Exception as e:
        print(f"Could not open folder automatically: {e}")
        print(f"Please navigate to: {folder_path}")
        return False

def print_tree(path, prefix="", is_last=True):
    """Print directory tree structure."""
    if path.is_dir():
        print(f"{prefix}{'└── ' if is_last else '├── '}{path.name}/")
        prefix += "    " if is_last else "│   "
        
        # Get all items and sort them (directories first, then files)
        items = list(path.iterdir())
        dirs = [item for item in items if item.is_dir()]
        files = [item for item in items if item.is_file()]
        all_items = sorted(dirs) + sorted(files)
        
        for i, item in enumerate(all_items):
            is_last_item = i == len(all_items) - 1
            if item.is_dir():
                print_tree(item, prefix, is_last_item)
            else:
                print(f"{prefix}{'└── ' if is_last_item else '├── '}{item.name}")

if __name__ == "__main__":
    try:
        create_project_structure()
        
        # Get the path to the created project
        script_dir = Path(__file__).parent
        project_path = script_dir / "gst_automation_tool"
        
        # Ask user if they want to open the folder
        response = input("\nWould you like to open the project folder? (y/n): ").lower().strip()
        if response in ['y', 'yes']:
            print("Opening project folder...")
            if open_folder(project_path):
                print("✓ Folder opened successfully!")
        
    except Exception as e:
        print(f"Error creating project structure: {e}")
        exit(1)