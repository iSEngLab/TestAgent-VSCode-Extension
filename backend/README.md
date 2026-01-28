# TestAgent Backend 

This directory provides the FastAPI service that executes the TestAgent workflow. The backend exposes task-based and streaming APIs used by the VS Code extension.

Refer to the root `README.md` for setup. This document focuses on the backend workflow.

## Workflow Overview

The backend runs a multi-stage pipeline for repository-level unit test generation. The pipeline is coordinated by the task manager and executed by the Planner, Generator, and Reviewer stages.

## End-to-End Flow

1. Start the FastAPI service with `start_server.py`.
2. Submit a task to `POST /tasks` or use the streaming endpoint `POST /generate_test_case_stream`.
3. The task manager creates a task record with five predefined steps: `initState`, `methodAnalyzer`, `testPointsGenerator`, `testCaseGenerator`, and `testCaseAcceptor`.
4. The backend retrieves method metadata from the Code Knowledge Graph (CKG) using the Neo4j retriever.
5. The environment service configures base paths and injection directories for test generation.
6. The Planner analyzes the focal method and derives test points from the retrieved context.
7. The Generator produces candidate tests, compiles them, executes them, and collects coverage and mutation metrics.
8. The Reviewer aggregates results across test points and decides which tests are accepted.
9. The backend writes structured outputs to `result/report` and emits a final task result to the client.

## Task-Based Execution

- `POST /tasks` creates a task and runs it in the background.
- `GET /tasks/{task_id}` returns metadata for the task.
- `GET /tasks/{task_id}/progress` returns step-by-step progress.
- `GET /tasks/{task_id}/result` returns final test cases and summary data.
- `WS /ws/{task_id}` streams progress updates and results.

## Streaming Execution

- `POST /generate_test_case_stream` streams the same workflow as text, including intermediate step logs and final results.

## Core Components

- `main.py` orchestrates tasks, streaming, and API endpoints.
- `Planner.py` extracts method summaries and generates test points.
- `Generator.py` creates, compiles, and executes test cases with tool feedback.
- `Evaluator.py` reviews generated tests and produces acceptance decisions.
- `EnvironmentService.py` manages test injection and build execution.
- `CKGRetriever.py` and `RetrieverTools.py` handle CKG queries.
