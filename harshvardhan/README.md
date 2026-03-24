# Plagiarism Detection / Similarity Evaluator

This FastAPI application provides an endpoint to compare two Python code snippets and evaluate their structural similarity using Abstract Syntax Trees (AST).

## Usage

You can test the endpoint using the following `curl` command:

```bash
curl -X POST http://localhost:8000/evaluate-similarity \
-H "Content-Type: application/json" \
-d '{"code_a": "def foo():\n    print(1)", "code_b": "def bar():\n    print(2)"}'
```

If you pass invalid Python code that cannot be parsed, the API will return an HTTP 400 Bad Request:
```json
{
  "detail": "Syntax Error: Cannot evaluate invalid code."
}
```
