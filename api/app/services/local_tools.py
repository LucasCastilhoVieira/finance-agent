from app.services.rag_service import SOURCES, RagService

SEMANTIC_SEARCH = "semantic_search"

SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": SEMANTIC_SEARCH,
            "description": (
                "Semantic search over indexed spreadsheet expenses and the user's knowledge notes. "
                "Use for fuzzy questions such as 'how much did I spend on groceries' or to look up rules."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to look for, in natural language."},
                    "source": {
                        "type": "string",
                        "enum": list(SOURCES),
                        "description": "'spreadsheet' for expense rows, 'knowledge' for notes/rules, 'all' for both.",
                    },
                },
                "required": ["query"],
            },
        },
    }
]

NAMES = {schema["function"]["name"] for schema in SCHEMAS}


async def run(rag: RagService, name: str, arguments: dict) -> str:
    if name == SEMANTIC_SEARCH:
        return await rag.search(arguments["query"], arguments.get("source", "all"))
    raise KeyError(name)
