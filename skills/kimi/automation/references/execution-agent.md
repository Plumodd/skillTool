# Agent Execution

Agent execution performs open-ended model work. Each mode has exactly one compatible result kind.
Omit `allowedTools` to use the default tool set for the execution mode.

## Model Choice

Before creating or updating an Agent Automation, call `AutomationControl` with `action: "listModels"` and use an exact alias it returns.

- Within the Kimi K series, higher numeric versions indicate stronger capabilities; for example, K3 is more capable than K2.x.
- Honor the user's model choice. When the user does not specify a model, default to an available K2.x model for routine tasks; prefer a more capable available model for complex reasoning or demanding work.
- Apply this rule to both `background` and `local_conversation` modes. Do not hardcode a specific model version as the default.
- Model aliases may vary. Use an exact alias from `listModels`; never construct an alias from a model version or assume a fixed alias pattern.
- If no suitable model can be identified in the returned list, omit `modelAlias` to use the current default model.

## Background Artifact

Use a background Agent for open-ended model work such as research, summarization, classification, extraction, or semantic analysis that must produce structured data for a Widget. Do not schedule it more often than once per hour unless the user explicitly asks for a shorter cycle; the cadence floor lives in `SKILL.md` under "Choose A Trigger":

```json
{
  "automationId": "automation_generated",
  "description": "Uses a background agent to analyze submitted material and produce a structured summary.",
  "execution": {
    "kind": "agent",
    "mode": "background",
    "prompt": "Analyze the submitted material and produce the requested structured result."
  },
  "result": {
    "kind": "artifact",
    "schema": {
      "type": "object",
      "properties": { "summary": { "type": "string" } },
      "required": ["summary"],
      "additionalProperties": true
    }
  }
}
```

`AutomationResources` and `AutomationOutput` are injected by the runtime. Call `AutomationOutput({ artifact, files? })` exactly once, after the final artifact is ready. Use `mode: "background"` only with `result.kind: "artifact"`. File input and output go through `AutomationResources`; see `files.md`.

`InAppBrowser` is unavailable in background Agent runs, even when listed in `allowedTools`.
Do not write background prompts that depend on it.

## Local Conversation

Use a local conversation when the Automation should perform open-ended work in a local workspace and leave a durable conversation. For open-ended Agent work whose result does not need Widget delivery, prefer this mode over `background`. The default recipe includes a notification, but notification is optional:

```json
{
  "automationId": "automation_generated",
  "description": "Reviews the selected local project and stores the result as a durable conversation.",
  "execution": {
    "kind": "agent",
    "mode": "local_conversation",
    "workspace": { "kind": "current" },
    "prompt": "Review the workspace and summarize the current project state."
  },
  "result": { "kind": "conversation" },
  "delivery": [
    {
      "kind": "notification",
      "title": "Workspace review finished",
      "desktop": true,
      "actionContext": { "action": "open_run" }
    }
  ]
}
```

For `local_conversation`, always provide a workspace. `workspace.kind: "current"` is resolved when
the Automation is created and persisted as the current project's canonical absolute path. When the
current conversation uses a Daimon-managed temporary workspace, `current` resolves to the agent's
default workspace so scheduled results remain loose conversations instead of creating a project
group for the temporary directory. Use
`{ "kind": "path", "path": "/absolute/project/path" }` to bind another existing project.
Automation-owned directories remain asset/run storage, not the local conversation's project. The
completed run stores `conversationKey`; the notification is a separate delivery result.

Use `mode: "local_conversation"` only with `result.kind: "conversation"`. Use `timeoutMs` when the default agent limit is not appropriate.
