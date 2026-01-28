# TestAgent VS Code Extension

The TestAgent VS Code extension provides an IDE interface for repository-level unit test generation. It connects to the TestAgent backend and a Neo4j instance that stores the Code Knowledge Graph (CKG).

This document describes the extension workflow. For system setup, refer to the repository root `README.md`.

## Workflow Overview

The extension coordinates a multi-stage workflow that aligns with the Planner, Generator, and Reviewer stages in the backend. It presents testable methods, triggers test generation, and injects accepted tests back into the project.

## End-to-End Flow

1. Open a Java project in VS Code.
2. Launch the TestAgent sidebar from the Activity Bar.
3. Configure runtime settings (Neo4j connection, backend endpoint, CKG JAR path, LLM settings).
4. Build the Code Knowledge Graph:
   - Use "Generate Knowledge Graph" to analyze the project and populate the CKG in Neo4j.
5. Browse testable methods:
   - The sidebar lists methods derived from the CKG.
6. Select focal methods:
   - Select one or multiple methods for test generation.
7. Generate tests:
   - The extension calls the backend streaming endpoint and displays progress.
8. Review results:
   - Test cases, coverage, and mutation summaries are returned by the backend.
9. Inject accepted tests:
   - Use "Inject Test Case" or "Inject All Test Cases" to write test files into the project test directory.

## Configuration

Edit `config/userConfig.json` or use the Settings view in the extension UI.

```json
{
  "neo4j": {
    "serverUrl": "bolt://localhost:7687",
    "serverUser": "neo4j",
    "serverPassword": "your-neo4j-password"
  },
  "testAgent": {
    "recursionLimit": 50,
    "openaiApiBase": "https://api.openai.com/v1",
    "openaiApiKey": "your-openai-api-key",
    "enableNativeFunctionCall": false,
    "limitRetrieveTestCase": false,
    "ckgConstructionJarPath": "/path/to/CKGConstruction-1.0-SNAPSHOT.jar",
    "testGenerationApiUrl": "http://localhost:8000/generate_test_case_stream",
    "testGenerationLimit": 50
  }
}
```

## Commands

- Generate Knowledge Graph
- Generate Test Cases
- Inject Test Case
- Inject All Test Cases
- Show Knowledge Graph
- Jump to Method
- Refresh Methods

## License

MIT License. See `LICENSE` in the repository root.
