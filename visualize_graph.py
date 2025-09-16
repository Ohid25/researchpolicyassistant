#!/usr/bin/env python3
"""
CLI script to visualize the LangGraph workflow with multiple format options
"""

import sys
import argparse

def main():
    parser = argparse.ArgumentParser(description="Visualize Policy Research Assistant LangGraph Workflow")
    parser.add_argument("--ascii", action="store_true", help="Show ASCII graph only")
    parser.add_argument("--stats", action="store_true", help="Show statistics only")
    parser.add_argument("--mermaid", action="store_true", help="Show Mermaid diagram only")
    parser.add_argument("--png", action="store_true", help="Generate PNG file only")
    parser.add_argument("--formats", action="store_true", help="Show available formats")
    parser.add_argument("--save", action="store_true", help="Save all diagrams to files in graphs/ folder")
    parser.add_argument("--clean", action="store_true", help="Clean up old graph files before generating new ones")
    parser.add_argument("--output", "-o", help="Output filename (saved in graphs/ folder)")
    
    args = parser.parse_args()
    
    try:
        from workflow import (
            print_graph_ascii, 
            print_graph_stats, 
            generate_mermaid_diagram,
            save_graph_png,
            save_ascii_diagram,
            print_graph_formats,
            visualize_workflow,
            clean_graphs_folder
        )
        
        # Clean up old files if requested
        if args.clean:
            clean_graphs_folder()
        
        if args.ascii:
            print_graph_ascii()
            if args.save:
                save_ascii_diagram(args.output or "workflow_ascii.txt")
        elif args.stats:
            print_graph_stats()
        elif args.mermaid:
            generate_mermaid_diagram(save_to_file=args.save, filename=args.output or "workflow_diagram.mmd")
        elif args.png:
            filename = args.output or "workflow_graph.png"
            save_graph_png(filename)
        elif args.formats:
            print_graph_formats()
        elif args.save:
            # Save all formats
            visualize_workflow(save_files=True)
        else:
            # Show all formats by default
            visualize_workflow()
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure workflow.py is in the same directory.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()