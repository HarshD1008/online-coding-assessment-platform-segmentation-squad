import difflib
import database
import re
import urllib.request
import urllib.parse
import json
import tree_sitter
import tree_sitter_python
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_java

# Initialize Tree-Sitter Languages
LANGUAGES = {
    "python": tree_sitter.Language(tree_sitter_python.language()),
    "c": tree_sitter.Language(tree_sitter_c.language()),
    "cpp": tree_sitter.Language(tree_sitter_cpp.language()),
    "java": tree_sitter.Language(tree_sitter_java.language()),
}

PARSERS = {}
for lang_name, lang_obj in LANGUAGES.items():
    parser = tree_sitter.Parser(lang_obj)
    PARSERS[lang_name] = parser

def normalize_ast(code_string: str, language: str = "python") -> list[str]:
    parser = PARSERS.get(language.lower())
    if not parser:
        parser = PARSERS["python"]
        
    tree = parser.parse(bytes(code_string, "utf8"))
    nodes_list = []
    
    def walk(node):
        if node.is_named:
            nodes_list.append(node.type)
        for child in node.children:
            walk(child)
            
    walk(tree.root_node)
    # Return empty list if no structural nodes found to simulate previous behavior on empty text
    return nodes_list

def calculate_similarity(nodes_a: list[str], nodes_b: list[str]) -> float:
    matcher = difflib.SequenceMatcher(None, nodes_a, nodes_b)
    return matcher.ratio() * 100.0

async def check_intra_assessment_collision(assessment_id: str, new_nodes: list[str]) -> float:
    cursor = database.submissions_collection.find({"assessment_id": assessment_id})
    highest_sim = 0.0
    
    async for doc in cursor:
        db_nodes = doc.get("ast_nodes", [])
        if not db_nodes:
            continue
        sim = calculate_similarity(new_nodes, db_nodes)
        if sim > highest_sim:
            highest_sim = sim
            
    return highest_sim

def detect_llm_heuristics(telemetry: dict) -> tuple[float, list[str]]:
    flags = []
    score = 0.0
    
    pastes = telemetry.get("pastes", [])
    tab_switches = telemetry.get("tabSwitches", [])
    keystrokes = telemetry.get("keystrokes", [])
    
    if len(pastes) > 0:
        flags.append("Paste event detected")
        score += 40.0
        for p in pastes:
            text = p.get("text", "")
            if len(text) > 100:
                flags.append(f"Large code chunk pasted ({len(text)} chars)")
                score += 30.0
                break
                
    if len(tab_switches) > 2:
        flags.append(f"Excessive tab switching ({len(tab_switches)} times)")
        score += 20.0
        
    if len(keystrokes) > 20:
        first_kd = keystrokes[0].get("timestamp", 0)
        last_kd = keystrokes[-1].get("timestamp", 0)
        duration_sec = (last_kd - first_kd) / 1000.0
        if duration_sec > 0:
            cpm = (len(keystrokes) / duration_sec) * 60
            if cpm > 600:
                flags.append(f"Superhuman typing speed ({int(cpm)} CPM)")
                score += 30.0

    return min(100.0, score), flags


def perform_global_web_search(code: str) -> list[str]:
    """
    Real global web scraping using Google Search via Serper.dev.
    Extracts custom identifiers from the code to cross-reference StackOverflow & GitHub natively.
    """
    words = re.findall(r'[a-zA-Z_]\w{2,}', code)
    if not words:
        return []
    
    # Sort by length descending to grab custom class/method names first
    words = sorted(list(set(words)), key=len, reverse=True)
    
    # Grab the top 5 longest identifiers 
    query_words = words[:5]
    query = " ".join(query_words) + " site:stackoverflow.com OR site:github.com"
    
    url = "https://google.serper.dev/search"
    payload = json.dumps({"q": query})
    headers = {
        'X-API-KEY': 'b7fea74c7d5762f8c3d8ac5ce22dada000aee5dd',
        'Content-Type': 'application/json'
    }
    
    matches = []
    try:
        req = urllib.request.Request(url, data=payload.encode('utf8'), headers=headers)
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read())
            organic = data.get("organic", [])
            for item in organic[:3]:
                matches.append(item.get("link", ""))
    except Exception as e:
        print(f"Serper API search failed: {e}")
        pass
        
    return matches
