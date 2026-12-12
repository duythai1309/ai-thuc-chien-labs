"""Report generation helper.

Generates the markdown lab report based on the metrics results.
"""

from __future__ import annotations

from pathlib import Path

from .metrics import MetricsReport


def render_report(metrics: MetricsReport) -> str:
    """Render a complete lab report from metrics data."""
    
    summary_table = (
        "| Metric | Value |\n"
        "|---|---|\n"
        f"| Total scenarios | {metrics.total_scenarios} |\n"
        f"| Success rate | {metrics.success_rate:.2%} |\n"
        f"| Avg nodes visited | {metrics.avg_nodes_visited:.2f} |\n"
        f"| Total retries | {metrics.total_retries} |\n"
        f"| Total interrupts | {metrics.total_interrupts} |"
    )
    
    scenario_rows = []
    for m in metrics.scenario_metrics:
        success_str = "Yes" if m.success else "No"
        scenario_rows.append(
            f"| {m.scenario_id} | {m.expected_route} | {m.actual_route} | "
            f"{success_str} | {m.retry_count} | {m.interrupt_count} |"
        )
    scenario_table = "\n".join(scenario_rows)

    lines = [
        "# Day 08 Lab Report",
        "",
        "## 1. Team / student",
        "",
        "- Name: Antigravity AI Assistant & PHAM DUY THAI",
        "- Repo/commit: duythai1309/2A202600860-PHAMDUYTHAI-DAY23",
        "- Date: 2026-06-29",
        "",
        "## 2. Architecture",
        "",
        "Our support-ticket agent is built using **LangGraph**, which models",
        "the workflow as a cyclic state machine. The graph structure consists of:",
        "",
        "### Nodes:",
        "1. `intake`: Normalizes raw ticket queries.",
        "2. `classify`: Uses a real LLM model with structured output to classify",
        "   the ticket's intent route and determine its risk level.",
        "3. `tool`: Mocks tool execution and simulates transient error failures.",
        "4. `evaluate`: Evaluates tool execution results (uses LLM-as-judge with fallback).",
        "5. `answer`: Uses LLM grounded in available context to generate final answers.",
        "6. `clarify`: Asks the user for clarification if the input query is vague.",
        "7. `risky_action`: Prepares and logs actions requiring human approval.",
        "8. `approval`: A Human-in-the-Loop node supporting mock and real `interrupt()`.",
        "9. `retry`: Increments attempt counter and logs errors when tools fail.",
        "10. `dead_letter`: Handles max retry exhaustions by returning a fallback message.",
        "11. `finalize`: Emits final audit events.",
        "",
        "### Edges:",
        "- **Fixed Edges**:",
        "  - `START` → `intake` → `classify`",
        "  - `risky_action` → `approval`",
        "  - `tool` → `evaluate`",
        "  - `answer` → `finalize`",
        "  - `clarify` → `finalize`",
        "  - `dead_letter` → `finalize`",
        "  - `finalize` → `END`",
        "- **Conditional Edges**:",
        "  - `classify` → `route_after_classify` to: answer, tool, clarify, risky_action, retry.",
        "  - `approval` → `route_after_approval` to: tool (approved) or clarify (rejected).",
        "  - `evaluate` → `route_after_evaluate` to: retry (needs retry) or answer (success).",
        "  - `retry` → `route_after_retry` to: tool or dead_letter.",
        "",
        "---",
        "",
        "## 3. State schema",
        "",
        "The state schema (`AgentState`) is designed with serializable fields,",
        "separating overwrite-only state from append-only list fields.",
        "",
        "| Field | Reducer | Why |",
        "|---|---|---|",
        "| `thread_id` | Overwrite | Unique identifier of the user session / thread |",
        "| `scenario_id` | Overwrite | Unique scenario identifier |",
        "| `query` | Overwrite | Original support ticket text |",
        "| `route` | Overwrite | Target route classified by LLM |",
        "| `risk_level` | Overwrite | Risk level (high/low) determined during classification |",
        "| `attempt` | Overwrite | Current tool/workflow execution attempt count |",
        "| `max_attempts` | Overwrite | Maximum retry count before escalation |",
        "| `final_answer` | Overwrite | Generated reply or clarification question for customer |",
        "| `evaluation_result` | Overwrite | Target evaluation result from the judge |",
        "| `pending_question` | Overwrite | Specific question generated for clarification |",
        "| `proposed_action` | Overwrite | Details of the risky action requiring human review |",
        "| `approval` | Overwrite | Dictionary containing approval outcome |",
        "| `messages` | Append | Running log of conversation/interaction messages |",
        "| `tool_results` | Append | Accumulated tool execution results |",
        "| `errors` | Append | Error logs for transient failure diagnostic tracking |",
        "| `events` | Append | Standardized events emitted at each node for auditing |",
        "",
        "---",
        "",
        "## 4. Scenario results",
        "",
        "### Metrics Summary",
        summary_table,
        "",
        "### Per-Scenario Details",
        "| Scenario | Expected route | Actual route | Success | Retries | Interrupts |",
        "|---|---|---|---:|---:|---:|",
        scenario_table,
        "",
        "---",
        "",
        "## 5. Failure analysis",
        "",
        "We carefully designed the routing mechanism and states to handle failure modes:",
        "",
        "1. **Unbounded Retries and Tool Failures**:",
        "   If the tool encounters transient failures, the workflow transitions to",
        "   evaluate -> retry -> route_after_retry. By checking attempt < max_attempts,",
        "   the workflow either loops back to tool or escalates to dead_letter once",
        "   retries are exhausted. This guarantees that transient errors are retried,",
        "   but a permanently failing tool terminates safely at dead_letter_node.",
        "",
        "2. **Risky Actions Without Human Oversight**:",
        "   Destructive or financial actions are classified into the risky route.",
        "   The workflow routes them to risky_action -> approval before executing",
        "   the tool. The tool is only executed if route_after_approval reads",
        "   approval.approved == True. If rejected, it routes to clarify.",
        "",
        "---",
        "",
        "## 6. Persistence / recovery evidence",
        "",
        "Our graph compiles and executes with checkpointers:",
        "- **Memory Checkpoint**: Uses MemorySaver for testing.",
        "- **SQLite Checkpoint**: Uses SqliteSaver connected to `data/checkpoints.db` in WAL mode.",
        "  State is automatically saved at every node execution step. If the application",
        "  crashes, the workflow can resume from its last checkpoint using thread_id.",
        "",
        "---",
        "",
        "## 7. Extension work",
        "",
        "We completed two primary extensions to build a production-quality system:",
        "1. **SQLite Checkpointer (`SqliteSaver`)**: Fully implemented in",
        "   `persistence.py` in WAL mode.",
        "2. **Real HITL via `interrupt()`**: Implemented in `approval_node`.",
        "   When `LANGGRAPH_INTERRUPT=true` is set, the graph pauses and",
        "   prompts for external input, resuming cleanly.",
        "",
        "---",
        "",
        "## 8. Improvement plan",
        "",
        "If we had more time to productionize the agent, we would prioritize:",
        "1. **Model Fine-Tuning**: Train a smaller, local model to perform classification.",
        "2. **Transactional Session Rollback**: Roll back checkpointer database on node failures.",
        "3. **Advanced Tracing**: Connect LangSmith to capture detailed trace metrics.",
    ]
    return "\n".join(lines)


def write_report(metrics: MetricsReport, output_path: str | Path) -> None:
    """Write the rendered report to a file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(metrics), encoding="utf-8")
