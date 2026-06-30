from backend.core.resilient_json import ResilientJSONParser
from backend.core.ast_parser import ASTParser

def test_json_parser():
    print("Testing ResilientJSONParser...")
    
    # Test 1: Markdown wrapper
    text1 = "```json\n{\"key\": \"value\"}\n```"
    res1 = ResilientJSONParser.parse(text1)
    print(f"Test 1 (Markdown): {res1}")
    
    # Test 2: Trailing commas
    text2 = "{\n  \"a\": 1,\n  \"b\": 2,\n}"
    res2 = ResilientJSONParser.parse(text2)
    print(f"Test 2 (Trailing comma): {res2}")
    
    # Test 3: Garbage before/after
    text3 = "Here is the json you requested:\n{\"x\": [1,2,3]}\nEnjoy!"
    res3 = ResilientJSONParser.parse(text3)
    print(f"Test 3 (Garbage surrounding): {res3}")

def test_ast_parser():
    print("\nTesting ASTParser...")
    # Test parsing itself
    skeleton = ASTParser.get_file_skeleton("backend/core/resilient_json.py")
    print(skeleton)

if __name__ == "__main__":
    test_json_parser()
    test_ast_parser()
