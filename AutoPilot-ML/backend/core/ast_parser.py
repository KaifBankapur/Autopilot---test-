import ast
import os
from typing import Dict, List, Optional

class ASTParser:
    """
    Parses Python source files into skeleton views to save LLM context window space.
    Only extracts classes, function signatures, and docstrings.
    """

    @staticmethod
    def get_file_skeleton(filepath: str) -> str:
        """
        Parses a python file and returns a skeleton string representation.
        """
        if not os.path.exists(filepath):
            return f"Error: File {filepath} not found."
            
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                source = f.read()
        except Exception as e:
            return f"Error reading file {filepath}: {str(e)}"
            
        try:
            tree = ast.parse(source)
        except SyntaxError as e:
            return f"SyntaxError parsing {filepath}: {str(e)}\nProviding first 50 lines instead...\n" + "\n".join(source.splitlines()[:50])
            
        skeleton_lines = [f"# Skeleton view of {os.path.basename(filepath)}"]
        
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                skeleton_lines.append(f"\nclass {node.name}:")
                docstring = ast.get_docstring(node)
                if docstring:
                    # Keep docstring brief
                    brief_doc = docstring.split('\n')[0]
                    skeleton_lines.append(f"    \"\"\"{brief_doc}\"\"\"")
                
                # Get class methods
                for body_node in node.body:
                    if isinstance(body_node, ast.FunctionDef):
                        args = ASTParser._format_args(body_node.args)
                        skeleton_lines.append(f"    def {body_node.name}({args}):")
                        func_doc = ast.get_docstring(body_node)
                        if func_doc:
                            brief_func_doc = func_doc.split('\n')[0]
                            skeleton_lines.append(f"        \"\"\"{brief_func_doc}\"\"\"")
                        skeleton_lines.append("        ...")
                        
            elif isinstance(node, ast.FunctionDef):
                args = ASTParser._format_args(node.args)
                skeleton_lines.append(f"\ndef {node.name}({args}):")
                docstring = ast.get_docstring(node)
                if docstring:
                    brief_doc = docstring.split('\n')[0]
                    skeleton_lines.append(f"    \"\"\"{brief_doc}\"\"\"")
                skeleton_lines.append("    ...")
                
            elif isinstance(node, ast.AsyncFunctionDef):
                args = ASTParser._format_args(node.args)
                skeleton_lines.append(f"\nasync def {node.name}({args}):")
                docstring = ast.get_docstring(node)
                if docstring:
                    brief_doc = docstring.split('\n')[0]
                    skeleton_lines.append(f"    \"\"\"{brief_doc}\"\"\"")
                skeleton_lines.append("    ...")
                
        return "\n".join(skeleton_lines)

    @staticmethod
    def _format_args(args_node: ast.arguments) -> str:
        """Formats an ast.arguments node into a string."""
        arg_names = []
        for arg in args_node.args:
            arg_names.append(arg.arg)
        # simplistic argument parsing for skeleton
        if args_node.vararg:
            arg_names.append(f"*{args_node.vararg.arg}")
        if args_node.kwarg:
            arg_names.append(f"**{args_node.kwarg.arg}")
            
        return ", ".join(arg_names)
