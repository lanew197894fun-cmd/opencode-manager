import { z } from "@/lib/zod"
import { Tool } from "./tool"
import DESCRIPTION_WRITE from "./todowrite.txt"
import { Todo } from "../session/todo"

export const TodoWriteTool = Tool.define("todowrite", {
  description: DESCRIPTION_WRITE,
  parameters: z.object({
    todos: z
      .array(
        z.object({
          content: z.string().min(1, "Content is required"),
          status: z.enum(["pending", "in_progress", "completed", "cancelled"]).optional().default("pending"),
          priority: z.enum(["high", "medium", "low"]).optional().default("medium"),
        }),
      )
      .describe("The updated todo list"),
  }),
  formatValidationError(error) {
    const formattedErrors = error.issues
      .map((issue) => {
        const path = issue.path.length > 0 ? issue.path.join(".") : "root"
        return `  - ${path}: ${issue.message}`
      })
      .join("\n")

    return `Invalid parameters for tool 'todowrite':\n${formattedErrors}\n\nExpected payload format:\n  {\"todos\": [{\"content\": \"Task description\", \"status\": \"pending\", \"priority\": \"medium\"}, ...]}`
  },
  async execute(params, ctx) {
    await ctx.ask({
      permission: "todowrite",
      patterns: ["*"],
      always: ["*"],
      metadata: {},
    })

    Todo.update({
      sessionID: ctx.sessionID,
      todos: params.todos,
    })
    return {
      title: `${params.todos.filter((x) => x.status !== "completed").length} todos`,
      output: JSON.stringify(params.todos, null, 2),
      metadata: {
        todos: params.todos,
      },
    }
  },
})
